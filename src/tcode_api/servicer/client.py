"""Client for scheduling, executing, and clearing TCode from a fleet."""

import importlib
import logging
import math
import os
import time
from collections import Counter
from collections.abc import Sequence
from datetime import datetime
from itertools import batched
from typing import Any

import requests

import tcode_api.api as tc
from tcode_api.servicer.keyboard_input import flush_keys, get_key
from tcode_api.servicer.servicer_api import (
    ClearScheduleResponse,
    EnterTeachModeRequest,
    EnterTeachModeResponse,
    ExitTeachModeRequest,
    ExitTeachModeResponse,
    GetStatusResponse,
    ScheduleCommandRequest,
    ScheduleCommandResponse,
    SerialNumberLookupRequest,
    SerialNumberLookupResponse,
)
from tcode_api.types import CommandID, Matrix
from tcode_api.utilities import format_seconds, generate_id, mm, prompt_accept_deck_layout, rad

_logger = logging.getLogger(__name__)

_default_servicer_url = "http://localhost:8002"


def _make_schedule_request(command: tc.TCode) -> ScheduleCommandRequest:
    """Wrap a command for scheduling.

    `command_id`, `depends_on`, and `sync_group` are now inside `command`, but older servicers will
    only read them on the outside, so include both just in case.
    """
    return ScheduleCommandRequest(
        command_id=command.command_id,
        command=command.model_dump(),
        depends_on=command.depends_on,
        sync_group=command.sync_group,
    )


def _translate_ids(
    num_commands_with_id: Counter[CommandID],
    translation: dict[CommandID, CommandID],
    ids: list[CommandID],
) -> list[CommandID]:
    """Helper for _with_fresh_command_ids. Translate a reference (depends_on or similar) to the
    corresponding new ID."""
    for id in ids:
        count = num_commands_with_id[id]
        if count != 1:
            raise ValueError(f"Expected one command with ID {id}, found {count}")
    return [translation[id] for id in ids]


def _with_fresh_command_ids(commands: Sequence[tc.TCode]) -> list[tc.TCode]:
    """Give a list of commands fresh ID's. Also updates references to each other (depends_on, etc.).

    This lets a script run twice on one servicer, which doesn't accept a repeated ID.

    Commands with duplicate ID's are allowed, as long as nobody depends_on them etc. That way, a
    human copy-pasting chunks of .tc doesn't have to update or delete the ID's.

    :raises ValueError: If a command refers to an ID that isn't in exactly one of the commands.
    """
    new_ids = [generate_id() for _ in commands]
    # Track how many commands use each ID, so we can fail if there are duplicates and something
    # refers to the ID.
    num_commands_with_id = Counter(command.command_id for command in commands)
    translation = {c.command_id: new_id for c, new_id in zip(commands, new_ids, strict=True)}

    # If you add another field that refers to a command ID, translate it here too.

    return [
        command.model_copy(
            update={
                "command_id": new_id,
                "depends_on": _translate_ids(num_commands_with_id, translation, command.depends_on),
                "sync_group": _translate_ids(num_commands_with_id, translation, command.sync_group),
            }
        )
        for command, new_id in zip(commands, new_ids, strict=True)
    ]


class TCodeServicerClient:
    """Python client for a TCode servicer.

    Intended to provide an interface with the Trilobio fleet via a single python class, sufficient
    for interacting with the fleet programmatically.
    """

    def __init__(
        self, servicer_url: str | None = None, tcode_api_version: str | None = None
    ) -> None:
        """Initialize the client.

        :param servicer_url: The URL of the TCode servicer to connect to. If not provided, assumes the servicer is running locally on port 8002.
        :param tcode_api_version: tcode-api version to use in requests.
            In production systems, this value is auto-populated correctly.
            When developing on tcode-api itself, specify this explicitly to ensure the client is using your developmental version.
        """

        self.servicer_url = servicer_url or _default_servicer_url
        self.tcode_api_version = tcode_api_version or importlib.metadata.version("tcode_api")
        self.timeout = (
            5  # Reference: https://docs.python-requests.org/en/latest/user/advanced/#timeouts
        )

        # Socket.IO user-input support (optional; used for teach-mode confirmations).
        self.socketio_path = os.getenv("TCODE_SOCKETIO_PATH", "socket.io")

    def _prompt_yes_no(self, prompt: str) -> bool:
        while True:
            ans = input(f"{prompt} (y/n): ").lower().strip()
            if ans in ("y", "yes"):
                return True
            if ans in ("n", "no"):
                return False
            print("Invalid input. Please enter 'y' or 'n'.")

    def _connect_socketio_user_input(self):
        """Connect a Socket.IO client to handle user_input_request events.

        The server uses Socket.IO (not a raw WebSocket) and emits `user_input_request`.
        Clients should respond by emitting `user_input_response`.

        Returns a connected socketio.Client-like instance, or None if socketio is unavailable.
        """
        try:
            import socketio  # type: ignore[import-untyped]  # noqa: PLC0415
        except Exception as e:  # pragma: no cover
            raise RuntimeError(
                "Socket.IO client support requires python-socketio to be installed. "
                "Install `python-socketio[client]` to enable teach-mode prompts."
            ) from e

        sio = socketio.Client(logger=False, engineio_logger=False)

        @sio.on("user_input_request")
        def _on_user_input_request(data: Any):
            if not isinstance(data, dict):
                _logger.warning("Ignoring invalid user_input_request payload: %r", data)
                return

            request_type = data.get("type")
            request_id = data.get("request_id")
            if request_id is None:
                _logger.warning("Ignoring user_input_request without request_id: %r", data)
                return

            if request_type == "boolean":
                message = str(data.get("message", "Confirm?"))
                value = self._prompt_yes_no(message)
                sio.emit(
                    "user_input_response",
                    {"type": "boolean", "request_id": str(request_id), "value": bool(value)},
                )
            else:
                _logger.warning(
                    "Unhandled user_input_request type=%r payload=%r", request_type, data
                )

        sio.connect(
            self.servicer_url,
            socketio_path=self.socketio_path,
            transports=["websocket"],
        )
        return sio

    def clear_schedule(self) -> ClearScheduleResponse:
        """Clear all of the currently scheduled (but as yet unexecuted) TCode commands on the fleet.

        :returns: A summary of what was cleared.
        """
        rsp = requests.delete(
            f"{self.servicer_url}/{self.tcode_api_version}/schedule", timeout=self.timeout
        )
        rsp.raise_for_status()
        return ClearScheduleResponse.model_validate_json(rsp.text)

    def clear_tcode_resolution(self) -> None:
        """Clear the mapping of TCode ids to real entities on the fleet.

        :note: This command internally calls ``clear_schedule()``, but NOT ``clear_labware()``.
        :note: This command does not clear the physical labware from the deck, merely their ids.
        """

        rsp = requests.delete(
            f"{self.servicer_url}/{self.tcode_api_version}/tcode_resolution", timeout=self.timeout
        )
        rsp.raise_for_status()

    def clear_labware(self) -> None:
        """Delete all of the current labware on the fleet.

        :note: "current labware on the fleet" includes all plates and tips, both on the deck and mounted on robots/pipettes.
        """
        rsp = requests.delete(
            f"{self.servicer_url}/{self.tcode_api_version}/deck", timeout=self.timeout
        )
        rsp.raise_for_status()

    def dump_tf_tree(self) -> None:
        """Write the current internal state tree to a file for debugging purposes."""
        rsp = requests.post(
            f"{self.servicer_url}/{self.tcode_api_version}/dump_tf_tree", timeout=self.timeout
        )
        rsp.raise_for_status()

    def clear_tf_tree_history(self) -> None:
        """Clear transform-tree mutation history (if the server supports it)."""
        rsp = requests.post(
            f"{self.servicer_url}/{self.tcode_api_version}/tf_tree/clear_history",
            timeout=self.timeout,
        )
        if rsp.status_code == 404:
            _logger.warning(
                "Servicer does not support /tf_tree/clear_history; skipping history clear."
            )
            return
        rsp.raise_for_status()

    def get_status(self) -> GetStatusResponse:
        """Return the current status of the servicer and fleet."""
        rsp = requests.get(
            f"{self.servicer_url}/{self.tcode_api_version}/status", timeout=self.timeout
        )
        rsp.raise_for_status()
        return GetStatusResponse.model_validate_json(rsp.text)

    def serial_number_lookup(self, id: str) -> str:
        """Look up the serial number associated with a given TCode id.

        :param id: The TCode id to look up.

        :returns: The serial number associated with the given TCode id.
        """
        rsp = requests.post(
            f"{self.servicer_url}/{self.tcode_api_version}/serial_number_lookup",
            json=SerialNumberLookupRequest(ids=[id]).model_dump(),
            timeout=self.timeout,
        )
        rsp.raise_for_status()
        rsp_valid = SerialNumberLookupResponse.model_validate_json(rsp.text)
        result = rsp_valid.results[id]
        if result.result.success:
            assert result.serial_number is not None  # mypy type narrowing
            return result.serial_number
        raise ValueError(
            f"Serial number lookup failed for id={id}: {result.result.message} (see debug logs for details)"
        )

    def schedule_command(
        self, command: tc.TCode, tcode_api_version: str | None = None
    ) -> ScheduleCommandResponse:
        """Append a single TCode command to the end of the current schedule.

        :param command: The TCode command to schedule.
        :param tcode_api_version: The version of the TCode API that the command was generated with.
            If not provided, the client's version will be used.

        :returns: A report on the attempted scheduling. See :py:class:`ScheduleCommandResponse` for details.
        """
        tcode_api_version = tcode_api_version or self.tcode_api_version
        rsp = requests.post(
            f"{self.servicer_url}/{tcode_api_version}/schedule_command",
            json=_make_schedule_request(command).model_dump(),
            timeout=self.timeout,
        )
        if requests.codes.ok != rsp.status_code:
            _logger.debug("command: %s", command)
            _logger.debug("response: %s", rsp.text)
        rsp.raise_for_status()
        return ScheduleCommandResponse.model_validate_json(rsp.text)

    def schedule_commands(
        self, commands: Sequence[tc.TCode], tcode_api_version: str | None = None
    ) -> list[ScheduleCommandResponse]:
        """Calls schedule_command() endpoint for a list of commands sequentially.

        :param commands: The commands to schedule.
        :param tcode_api_version: The version of the TCode API that the commands were generated with.
            If not provided, the client's version will be used.

        :returns: A list of reports on the attempted scheduling, in the same order as the commands were given. See :py:class:`ScheduleCommandResponse` for details.
        """
        tcode_api_version = tcode_api_version or self.tcode_api_version
        data = [_make_schedule_request(command).model_dump() for command in commands]
        rsp = requests.put(
            f"{self.servicer_url}/{tcode_api_version}/schedule_commands",
            json=data,
            timeout=self.timeout,
        )
        rsp.raise_for_status()
        return [ScheduleCommandResponse.model_validate(rsp_dict) for rsp_dict in rsp.json()]

    def set_run_state(self, state: bool) -> None:
        """Pause or start the execution of the current schedule.

        :param state: True to start/resume execution, False to pause.
        """
        rsp = requests.put(
            f"{self.servicer_url}/{self.tcode_api_version}/run_state",
            params={"state": state},
            timeout=self.timeout,
        )
        rsp.raise_for_status()

    def teach_point(self, robot_id: str) -> Matrix:
        """TUI-based tool to teach a point for the specified robot.

        J1, J3, and J4 go limp.

        J2 starts in zero-G mode, where it can be moved by hand. Press spacebar to switch between
        zero-G mode and jog (position) mode, where you can jog up and down with `w` and `s`. (`w`
        and `s` also enter jog mode, for convenience.)

        If the robot doesn't support torque mode, then you only get position mode (and spacebar does
        nothing). In addition, the robot will respond to vertical force on the FTS and jog up and
        down, to crudely mimic zero-G mode.

        Each jog finishes before the next key is read, and keys pressed meanwhile are dropped, so
        jogs don't queue up.

        `q` or `esc` to quit.

        :param robot_id: The ID of the robot to teach the point for.
            Use the ADD_ROBOT command to set the robot ID.

        :return: The matrix representing the taught point.
        """
        zero_g_message = "Zero-G mode - press `w`, `s`, or spacebar to switch to jog mode"
        jog_message = "Jog mode - press spacebar to switch to zero-G mode"
        transform: Matrix | None = None
        try:
            j2_position_mode = False
            supports_torque_mode = self._enter_teach_mode(robot_id, j2_position_mode)
            if supports_torque_mode:
                print("Teach mode - `w`/`s` jog up/down, `q` or `esc` to finish")
                print(zero_g_message)
            else:
                print("Manual Jog Controls (w|s = up|down)\nw|s|q")
            while True:
                flush_keys()
                key = get_key()
                match key:
                    case "w" | "s":
                        if supports_torque_mode and not j2_position_mode:
                            j2_position_mode = True  # The servicer switches J2 to jog it
                            print(jog_message)
                        self.schedule_command(
                            command=tc.MOVE_TO_JOINT_POSE(
                                robot_id=robot_id,
                                joint_positions=[
                                    rad(0),
                                    mm(0.5) if key == "w" else mm(-0.5),
                                    rad(0),
                                    rad(0),
                                ],
                                relative=True,
                            ),
                        )
                        self.set_run_state(True)
                        self._wait_for_empty_schedule()
                    case "space":
                        if not supports_torque_mode:
                            print("(robot doesn't support zero-G mode)")
                            continue
                        j2_position_mode = not j2_position_mode
                        self._enter_teach_mode(robot_id, j2_position_mode)
                        print(jog_message if j2_position_mode else zero_g_message)
                    case "esc" | "q":
                        print("Exiting")
                        break
                    case _:
                        print(f"Unrecognized key {key}")
        finally:
            rsp = requests.post(
                f"{self.servicer_url}/{self.tcode_api_version}/exit_teach_mode",
                json=ExitTeachModeRequest(robot_id=robot_id).model_dump(),
            )
            rsp.raise_for_status()
            response = ExitTeachModeResponse.model_validate(rsp.json())
            transform = response.transform

        assert transform is not None, (
            "teach_point() managed to fail calling teach_node endpoint(s) without raising an error?"
        )
        return transform

    def _enter_teach_mode(self, robot_id: str, j2_position_mode: bool) -> bool:
        """:return: whether the robot has torque mode, see `EnterTeachModeResponse`."""
        rsp = requests.post(
            f"{self.servicer_url}/{self.tcode_api_version}/enter_teach_mode",
            json=EnterTeachModeRequest(
                robot_id=robot_id, j2_position_mode=j2_position_mode
            ).model_dump(),
            timeout=self.timeout,
        )
        rsp.raise_for_status()
        return EnterTeachModeResponse.model_validate(rsp.json()).supports_torque_mode

    def _wait_for_empty_schedule(self) -> None:
        """Block until every scheduled command has finished."""
        while True:
            status = self.get_status()
            if not status.result.success:
                raise RuntimeError(f"Command {status.command_id} failed: {status.result.message}")
            if status.operation_count == 0:
                return
            time.sleep(0.05)

    def discover_fleet(self) -> None:
        """Scan the fleet for new robots, and update all robot states. Useful if you swapped tools manually as a developer."""
        rsp = requests.get(
            f"{self.servicer_url}/{self.tcode_api_version}/discover_fleet", timeout=20
        )
        rsp.raise_for_status()

    def execute_run_loop(
        self, display_progress: bool = True, resume_from_pause: bool = False
    ) -> None:
        """Run a blocking loop that monitors the servicer's status and exits when the current
            script is complete or an error occurs.

        :param resume_from_pause: If True, when the fleet pauses (eg. a PAUSE command), prompt
            on stdin and resume when the user presses enter.
        :note: This method can be interrupted with <Ctrl-C>, which will clear the robot state
            and exit cleanly.
        """
        self.set_run_state(True)
        time_start = datetime.now()
        while True:
            try:
                time.sleep(0.1)
                status = self.get_status()

                if status.operation_count == 0:
                    self.set_run_state(False)
                    if display_progress:
                        print("\nTCode script successfully executed")
                    return

                if not status.result.success:
                    msg = f"tcode service hit Runtime error on command(id={status.command_id}): {status.result.message} (see debug logs for stacktrace)"
                    if status.result.details is not None:
                        for line in status.result.details.get("traceback", "").split("\n"):
                            _logger.debug(line)
                    _logger.fatal(msg)
                    self.set_run_state(False)
                    if display_progress:
                        # Close the \r progress line; flush so the newline
                        # isn't left buffered when stdout is not a TTY.
                        print(flush=True)
                    raise RuntimeError(msg)

                if resume_from_pause and not status.run_state:
                    # Eg. a PAUSE command
                    input("\nPaused. Press enter to resume.")
                    self.set_run_state(True)
                    continue

                elapsed = (datetime.now() - time_start).total_seconds()
                if display_progress:
                    print(
                        f"\rTCode executing: {status.operation_count:> 6} commands remaining. Time elapsed: {format_seconds(elapsed)}",
                        end="",
                        flush=True,
                    )
            except (KeyboardInterrupt, EOFError):
                print()  # newline
                self.set_run_state(False)
                self.clear_tcode_resolution()
                self.clear_labware()
                return
            except:
                print()  # newline
                raise

    def run_script(
        self,
        script: tc.TCodeScript,
        clean_environment: bool = True,
        batch_process: bool = False,
        enable_socketio_user_input: bool = True,
        display_progress: bool = True,
        prompt_deck_layout: bool = True,
        resume_from_pause: bool = False,
        replace_command_ids: bool = True,
    ) -> None:
        """Schedule and execute a TCode script on the fleet, starting from an empty state.

        This is a convenience method that combines scheduling, starting execution, and monitoring
        into a single call.

        :param script: The TCode script to run.
        :param clean_environment: If True, clear the current schedule, labware, and TCode resolution
            before running the script.
        :param batch_process: If True, schedule commands in batches of 100 to reduce the number of
            HTTP requests. This is useful for large scripts. Defaults to False
        :param enable_socketio_user_input: If True, connect a Socket.IO client to handle
            user_input_request events. This is useful for teach-mode confirmations.
        :param display_progress: If True, display progress of scheduling and execution in the console.
        :param prompt_deck_layout: If True, prompt the user to confirm the deck layout before
            running the script. This is useful for ensuring that the physical layout matches the
            expected layout.
        :param resume_from_pause: See `execute_run_loop`.
        :param replace_command_ids: If True, give each command a new ID, so that you can run the
            same script multiple times without restarting the servicer. See
            _with_fresh_command_ids(). If False, send the script's ID's as they are.
        """
        commands = (
            _with_fresh_command_ids(script.commands) if replace_command_ids else script.commands
        )

        sio = None
        if enable_socketio_user_input:
            # Some commands (ex. CALIBRATE_LABWARE_HOLDER with a pipette) block awaiting
            # confirmation over Socket.IO. Attach a lightweight client so CLI runs can proceed.
            try:
                sio = self._connect_socketio_user_input()
            except Exception as e:
                _logger.warning("Socket.IO user input disabled (%s)", e)
                sio = None

        if clean_environment:
            self.clear_schedule()
            self.clear_labware()
            self.clear_tcode_resolution()
            self.clear_tf_tree_history()
            self.discover_fleet()

        if prompt_deck_layout:
            prompt_accept_deck_layout(script)

        total_commands = len(commands)

        if not batch_process:
            for i, command in enumerate(commands):
                _logger.debug("Scheduling C%03d %s", i, command.type)
                rsp = self.schedule_command(command)
                if not rsp.result.success:
                    msg = f"tcode service schedule_command({command.type}) unsuccessful: {rsp.result.message} (see debug logs for stacktrace)"
                    if rsp.result.details is not None:
                        for line in rsp.result.details.get("traceback", "").split("\n"):
                            _logger.debug(line)
                    raise RuntimeError(msg)
        else:
            batch_size = 100
            scheduled_count = 0
            command_size_digit_count = math.floor(math.log10(len(script.commands))) + 1
            if display_progress:
                print(
                    f"\rTCode scheduling {scheduled_count:> {command_size_digit_count}}/{len(script.commands)}",
                    end="",
                    flush=True,
                )

            for batch_index, command_batch in enumerate(batched(commands, batch_size)):
                scheduled_count = batch_index * batch_size + len(command_batch)
                _logger.info("Scheduled %d/%d commands", scheduled_count, total_commands)

                rsp_list = self.schedule_commands(command_batch)
                for res in rsp_list:
                    if not res.result.success:
                        msg = (
                            "tcode service schedule_commands unsuccessful: "
                            f"{res.result.message} (see debug logs for stacktrace)"
                        )
                        if res.result.details is not None:
                            for line in res.result.details.get("traceback", "").split("\n"):
                                _logger.debug(line)
                        print()  # new line
                        raise RuntimeError(msg)

                if display_progress:
                    print(
                        f"\rTCode scheduling {scheduled_count:> {command_size_digit_count}}/{len(script.commands)}",
                        end="",
                    )
        print()  # new line
        try:
            self.execute_run_loop(display_progress, resume_from_pause)
        finally:
            try:
                if sio is not None:
                    sio.disconnect()
            except Exception:
                pass
