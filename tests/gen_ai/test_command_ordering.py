"""Tests for ``command_id``, ``depends_on`` and ``sync_group`` on TCode commands.

.. note:: Written by Claude Opus 5.6.
"""

import typing
import unittest
from unittest import mock

import tcode_api.api as tc
from tcode_api.api.compat import load_api_object
from tcode_api.schemas.commands.base.tcode_command.v1 import BaseTCodeCommandV1
from tcode_api.servicer import client as client_module
from tcode_api.servicer.client import TCodeServicerClient, _with_fresh_command_ids
from tcode_api.servicer.servicer_api import ScheduleCommandRequest


def _comment(**kwargs) -> tc.COMMENT:
    return tc.COMMENT(text="hello", **kwargs)


class TestCommandFields(unittest.TestCase):
    """The fields themselves."""

    def test_every_command_has_them(self) -> None:
        command_types = typing.get_args(typing.get_args(tc.TCode)[0])
        self.assertGreater(len(command_types), 1)
        for command_type in command_types:
            self.assertTrue(issubclass(command_type, BaseTCodeCommandV1), command_type)

    def test_default_ids_are_unique(self) -> None:
        self.assertNotEqual(_comment().command_id, _comment().command_id)

    def test_script_round_trip(self) -> None:
        first = _comment()
        script = tc.TCodeScript.new("test")
        script.commands = [first, _comment(depends_on=[first.command_id], sync_group=["x"])]
        restored = tc.TCodeScript.model_validate_json(script.model_dump_json())
        self.assertEqual(restored.commands, script.commands)

    def test_loading_data_without_them(self) -> None:
        command = load_api_object({"type": "COMMENT", "schema_version": 1, "text": "hello"})
        assert isinstance(command, tc.COMMENT)
        self.assertTrue(command.command_id)
        self.assertEqual(command.depends_on, [])


class TestScheduleCommandRequest(unittest.TestCase):
    """The deprecated fields on the request."""

    def test_copied_to_command(self) -> None:
        request = ScheduleCommandRequest(
            command_id="a", command={"type": "COMMENT"}, depends_on=["b"], sync_group=[]
        )
        self.assertEqual(
            request.command,
            {"type": "COMMENT", "command_id": "a", "depends_on": ["b"], "sync_group": []},
        )

    def test_command_alone(self) -> None:
        data = _comment(depends_on=["b"]).model_dump()
        self.assertEqual(ScheduleCommandRequest(command=data).command, data)

    def test_overrides_command(self) -> None:
        data = _comment(depends_on=["b"], sync_group=["x"]).model_dump()
        request = ScheduleCommandRequest(command_id="a", command=data, depends_on=["c"])
        self.assertEqual(request.command, {**data, "command_id": "a", "depends_on": ["c"]})


class TestWithFreshCommandIds(unittest.TestCase):
    """Translating a script's command IDs."""

    def test_translates_references(self) -> None:
        # `a` refers forward to `b`, as sync_group usually does.
        a = _comment(command_id="a", sync_group=["b"])
        b = _comment(command_id="b", sync_group=["a"])
        c = _comment(command_id="c", depends_on=["a", "b"])

        new_a, new_b, new_c = _with_fresh_command_ids([a, b, c])

        self.assertEqual(len({"a", "b", "c", new_a.command_id, new_b.command_id}), 5)
        self.assertEqual(new_a.sync_group, [new_b.command_id])
        self.assertEqual(new_b.sync_group, [new_a.command_id])
        self.assertEqual(new_c.depends_on, [new_a.command_id, new_b.command_id])
        self.assertEqual(a.sync_group, ["b"], "the original was changed")

    def test_translates_sila_wait(self) -> None:
        wait = tc.SILA_WAIT(module_id="m", sila_command_id="a")
        new_a, new_wait = _with_fresh_command_ids([_comment(command_id="a"), wait])
        assert isinstance(new_wait, tc.SILA_WAIT)
        self.assertEqual(new_wait.sila_command_id, new_a.command_id)

    def test_fresh_every_time(self) -> None:
        commands = [_comment()]
        first, second = _with_fresh_command_ids(commands), _with_fresh_command_ids(commands)
        self.assertNotEqual(first[0].command_id, second[0].command_id)

    def test_same_command_twice(self) -> None:
        command = _comment()
        first, second = _with_fresh_command_ids([command, command])
        self.assertNotEqual(first.command_id, second.command_id)

    def test_bad_references(self) -> None:
        repeated = _comment()
        for commands in (
            [_comment(depends_on=["missing"])],
            [repeated, repeated, _comment(depends_on=[repeated.command_id])],
        ):
            with self.assertRaisesRegex(ValueError, "Expected one command"):
                _with_fresh_command_ids(commands)


class TestClient(unittest.TestCase):
    """What the client sends."""

    def test_schedule_commands_body(self) -> None:
        a = _comment()
        b = _comment(depends_on=[a.command_id])
        with mock.patch.object(client_module.requests, "put") as put:
            put.return_value.json.return_value = []
            TCodeServicerClient().schedule_commands([a, b])
        body = put.call_args.kwargs["json"]
        self.assertEqual([d["command"] for d in body], [a.model_dump(), b.model_dump()])
        # Older servicers only read these.
        self.assertEqual(body[1]["command_id"], b.command_id)
        self.assertEqual(body[1]["depends_on"], [a.command_id])
