"""TCode servicer API request-response structures."""

from typing import Annotated, Any, Mapping, MutableMapping, Self, TypeAlias

from pydantic import BaseModel, Field, field_serializer, model_validator

import tcode_api.api as tc
from tcode_api.error import TCodeResultReport
from tcode_api.types import CommandID, Matrix, identity_transform
from tcode_api.utilities import generate_id

RawCommandData: TypeAlias = Annotated[
    Mapping[str, Any],
    Field(
        description="Raw tcode-api schema; will be migrated (if necessary) on load. See ``tcode_api.TCode`` for full structure example.",
        examples=[
            tc.MOVE_TO_LOCATION(
                type="MOVE_TO_LOCATION",
                schema_version=2,
                robot_id=generate_id(),
                location=tc.LocationAsLabwareIndex(
                    type="LocationAsLabwareIndex",
                    schema_version=1,
                    labware_id=generate_id(),
                    location_index=0,
                    well_part=tc.WellPartType.BOTTOM,
                ),
                location_offset=identity_transform(),
                flange=None,
                flange_offset=identity_transform(),
                path_type=None,
                trajectory_type=None,
                speed=None,
            ).model_dump()
        ],
    ),
]


class Result(BaseModel):
    """Result object for standardizing display of successes and failures."""

    success: bool
    code: str
    message: str | None = None
    details: dict | None = None

    @classmethod
    def from_tcode_result_report_interface(cls, result_report: TCodeResultReport) -> Self:
        return cls(
            success=result_report.success,
            code=result_report.code,
            message=result_report.message,
            details=result_report.details,
        )

    @field_serializer("details")
    def serialize_details(self, details: dict | None, info) -> dict | None:
        """Custom serializer for details field to avoid serialization issues on 'pint.Quantity' objects."""
        if details is None:
            return None
        serialized_details = {}
        for key, value in details.items():
            serialized_details[key] = str(value)
        return serialized_details


class DiscoverFleetRequest(BaseModel):
    """Request object for discover_fleet endpoint."""

    robot_serial_numbers: list[str] = Field(
        default_factory=list,
        description="List of robot serial numbers to discover. If empty, all robots will be discovered.",
        examples=[["T0001V0105F01L00N0001", "T0001V0105F01L00N0002"]],
    )


class DiscoverFleetResponse(BaseModel):
    """Response object for discover_fleet endpoint."""


class ClearScheduleResponse(BaseModel):
    """Response object for clear_schedule endpoint."""

    cleared_commands: list[tc.TCode]


class RobotStatusDetail(BaseModel):
    """Per-robot status information."""

    robot_id: str
    serial_number: str | None = Field(
        default=None,
        description="Physical serial number of the robot, when it has been resolved.",
    )
    command_id: CommandID | None
    queue_depth: int
    run_state: bool
    result: Result


class GetStatusResponse(BaseModel):
    """Response object for get_status endpoint."""

    command_id: CommandID | None
    operation_count: int
    run_state: bool
    result: Result
    robots: list[RobotStatusDetail] = Field(default_factory=list)
    mock: bool = Field(
        default=False,
        description="Whether the server is running against a mock fleet.",
    )


class ScheduleCommandRequest(BaseModel):
    """Request object for the schedule_command endpoint.

    `command_id`, `depends_on` and `sync_group` are now inside the `command` object, so passing them
    in here is deprecated. Still, if you do pass them in, they'll overwrite the ones in `command`.

    :param command: The raw TCode command payload.

    :raises ValueError: If a field is set both here and on the command, to different values.
    """

    command_id: CommandID | None = None
    command: RawCommandData
    depends_on: list[CommandID] | None = None
    sync_group: list[CommandID] | None = None

    @model_validator(mode="after")
    def _copy_fields_to_command(self) -> Self:
        for name in ("command_id", "depends_on", "sync_group"):
            value = getattr(self, name)
            if value is None:
                continue
            if self.command.get(name, value) != value:
                raise ValueError(f"Conflicting {name}: {value} vs {self.command[name]} on command")
            self.command = {**self.command, name: value}
        return self


class ScheduleCommandResponse(BaseModel):
    """Response object for the schedule_command endpoint."""

    state: MutableMapping[
        str, Any
    ]  # A serialized FleetStateSnapshot, cannot use directly due to pyrsistent implementation
    result: Result


class ScheduleCommandsRequest(BaseModel):
    """Request object for the schedule_commands endpoint."""

    commands: list[ScheduleCommandRequest]


class EnterTeachModeRequest(BaseModel):
    """Request to enter teach mode, or (if already in teach mode) switch J2's position mode.

    Idempotent.

    :param robot_id: target robot ID
    :param j2_position_mode: True puts J2 in position mode, so it can be jogged ("jog mode"). False
        (default) puts it in torque-based zero-G mode.
    """

    robot_id: str
    j2_position_mode: bool = False


class EnterTeachModeResponse(BaseModel):
    """Response from entering teach mode.

    :param result: Response metadata
    :param supports_torque_mode: whether the robot's joints have torque mode, i.e. whether zero-G
        mode is available.
    """

    result: Result
    supports_torque_mode: bool = False


class ExitTeachModeRequest(BaseModel):
    """Request to exit teach mode, saving current location.

    :param robot_id: target robot ID
    """

    robot_id: str


class ExitTeachModeResponse(BaseModel):
    """Response from exiting teach mode.

    :param result: Response metadata
    :param transform: transformation matrix of tool control point relative to robot base.
    """

    result: Result
    transform: Matrix


class SerialNumberLookupRequest(BaseModel):
    """tcode-servicer serial_number_lookup endpoint request data structure."""

    ids: list[str] = Field(
        description="IDs to look up. Interpreted as referencing an entity with a SerialNumber (ex. a robot or tool)",
    )


class SerialNumberLookupResult(BaseModel):
    """Individual result entry for a single ID lookup in the serial_number_lookup endpoint."""

    serial_number: str | None = Field(
        default=None,
        description="Resolved serial number, or null if resolution failed for any reason (including not found).",
        examples=["T0004V0102F01L00N0001", "T0001V0105F01L00N0001", None],
    )
    result: Result = Field(
        description="Result of the lookup attempt, including success status and error details if applicable.",
    )


class SerialNumberLookupResponse(BaseModel):
    """tcode-servicer serial_number_lookup endpoint response data structure."""

    results: dict[str, SerialNumberLookupResult] = Field(
        description="Mapping of input IDs to their corresponding lookup results, including resolved serial numbers and result metadata.",
    )


class TCodeCommandSchedulingReport(BaseModel):
    """Report from a single TCode command scheduling call."""

    command_id: CommandID
    command: tc.TCode
    result: Result
    duration: float


class TCodeSchedulingReport(BaseModel):
    """Report of a TCodeScript scheduling session."""

    command_reports: list[TCodeCommandSchedulingReport]
    start_time: str
    end_time: str
