"""Errors and relevant metadata raised for TCode endpoints.

Resources:
    When to declare custom exceptions: https://stackoverflow.com/q/57165380
    Exceptions vs. result structures: https://softwareengineering.stackexchange.com/a/405074
"""

import enum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field


class _TCodeResultReportBase(BaseModel):
    """Interface for returning results through TCode API for successful and failed operations."""

    type: str
    success: bool  # True if the operation was successful, False otherwise
    details: dict  # Machine-readable details about the error
    message: str  # Human-readable error message
    # code: str  # Domain-specific error code - defined in subclasses


# Validator


class ValidatorErrorCode(enum.StrEnum):
    """Domain-specific error code expected from TCode validation."""

    EMPTY_DECK_SLOT_NOT_FOUND = "empty_deck_slot_not_found"
    EMPTY_PIPETTE_TIP_GROUP = "empty_pipette_tip_group"
    EMPTY_TOOL_HOLDER_NOT_FOUND = "empty_tool_holder_not_found"
    EXTERNAL_SERVICE_UNREACHABLE = "external_service_unreachable"
    SIZE_LIMIT_EXCEEDED = "size_limit_exceeded"
    ID_EXISTS = "id_exists"

    #: Returned when a given id doesn't exist in the tcode service for the given entity type.
    #: This error could mean the id doesn't exist at all, or that it references an entity of a
    #: different type than expected, ex. robot_id passed for tool_id.
    ID_NOT_FOUND = "id_not_found"
    INTERNAL_ERROR = "internal_error"
    JOINT_COUNT_MISMATCH = "joint_count_mismatch"
    LID_NOT_FOUND = "lid_not_found"
    TRANSFORM_SIZE_LIMIT_EXCEEDED = "transform_size_limit_exceeded"

    #: Returned when a labware targeted for lidding doesn't support lids
    NO_LID_SUPPORT = "no_lid_support"
    NOT_IMPLEMENTED = "not_implemented"
    PIPETTE_TIP_GROUP_DISCARDED = "pipette_tip_group_discarded"
    PIPETTE_TIP_GROUP_NOT_FOUND = "pipette_tip_group_not_found"
    PIPETTE_TIP_NOT_MOUNTED = "pipette_tip_not_mounted"
    PIPETTE_VOLUME_LIMIT_EXCEEDED = "pipette_volume_limit_exceeded"
    TOOL_NOT_MOUNTED = "tool_not_mounted"
    TRASH_NOT_FOUND = "trash_not_found"
    UNEXPECTED_LABWARE = "unexpected_labware"
    UNEXPECTED_LABWARE_TYPE = "unexpected_labware_type"

    #: Returned when a lid is found on a labware targeted for lidding
    UNEXPECTED_LID = "unexpected_lid"
    UNEXPECTED_PIPETTE_TIP = "unexpected_pipette_tip"
    UNEXPECTED_PIPETTE_TIP_GROUP = "unexpected_pipette_tip_group"
    UNEXPECTED_TOOL = "unexpected_tool"
    UNITS_ERROR = "units_error"
    UNNECESSARY = "unnecessary"
    WRONG_TOOL_MOUNTED = "wrong_tool_mounted"

    #: Returned when a LocationAsLabwareIndex is invalid for the referenced labware
    #: ex. LocationAsLabwareIndex referencing a 96-well plate with index=100
    #: ex. ADD_PIPETTE_TIP_GROUP.pipette_tip_locations containing duplicate LocationAsLabwareIndex
    #:    entries
    INVALID_INDEX = "invalid_index"

    #: Returned when a target labware is incompatible with an operation
    #: ex. a lid is placed on a labware that it does not fit
    #: ex. a well plate is referenced in a LocationAsLabwareIndex passed to an ADD_PIPETTE_TIP_GROUP
    #:    command
    INCOMPATIBLE_LABWARE = "incompatible_labware"

    #: Returned when a target labware isn't described enough to perform an operation
    #: ex. a labware targeted by a location in an ADD_PIPETTE_TIP_GROUP command
    #:    doesn't specify row_count or column_count in its grid descriptor
    INSUFFICIENT_LABWARE_DESCRIPTION = "insufficient_labware_description"

    #: Returned when a targeted deck slot, tool holder, or other holder is already holding an item,
    #: and the operation requires it to be empty.
    #: ex. tc.REMOVE_LABWARE_LID.storage_holder referencing a deck slot that already contains a
    #: labware.
    HOLDER_OCCUPIED = "holder_occupied"

    #: Returned when a lid_id is provided to ADD_LABWARE, but the provided labware descriptor does
    #: not support lids.
    DESCRIPTOR_INCOMPATIBLE_WITH_LID = "descriptor_incompatible_with_lid"

    #: Returned when a labware descriptor with a lid is provided to ADD_LABWARE, but no lid_id is
    #: provided.
    LID_ID_REQUIRED = "lid_id_required"

    #: Returned when a list of pipette tip locations doesn't make a valid pipette tip group shape,
    #: e.g. any shape that isn't rectangular and continuous, like [A1, A2, A4] or [A1, A2, B3].
    INVALID_PIPETTE_TIP_GROUP_SHAPE = "invalid_pipette_tip_group_shape"

    #: Returned when a command with either-or parameters is provided with both or neither parameter
    #: ex. ADD_PIPETTE_TIP_GROUP with descriptor and pipette_tip_locations both provided
    #: ex. ADD_PIPETTE_TIP_GROUP with descriptor=None and pipette_tip_locations=None
    #: ex. ADD_PIPETTE_TIP_GROUP with descriptor=None and pipette_tip_locations=[]
    INVALID_EITHER_OR_PARAMETERS = "invalid_either_or_parameters"

    #: Returned when a VALIDATION_BARRIER's sync_group doesn't have one for every robot and module.
    INVALID_SYNC_GROUP = "invalid_sync_group"

    #: Returned when a LabwareDescriptor has an internal inconsistency.
    #: ex. CREATE_LABWARE with a PipetteTipBoxDescriptor whose grid dimensions don't match the
    #:    pipette_tip_layout dimensions.
    INVALID_LABWARE_DESCRIPTOR = "invalid_labware_descriptor"


class ValidatorError(_TCodeResultReportBase):
    """Base class for all tcode.validator errors."""

    type: Literal["ValidatorError"] = "ValidatorError"
    code: ValidatorErrorCode


# Scheduler


class SchedulerCode(enum.StrEnum):
    """Enumeration of the different response codes from the scheduler."""

    SUCCESS = "success"
    NOT_IMPLEMENTED = "not_implemented"


class SchedulerError(_TCodeResultReportBase):
    """Custom exception for the scheduler."""

    type: Literal["SchedulerError"] = "SchedulerError"
    code: SchedulerCode


# Resolver


class ResolverCode(str, enum.Enum):
    """Domain-specific code returned from TCode resolution.

    This code used in conjunction with the ResolverResult object to return fine-grained
    resolution debugging info to the user.
    """

    HOLDER_NOT_FOUND = "holder_not_found"
    MULTIPLE_MATCHING_ENTITIES = "multiple_entities"
    NO_DISCOVERED_ENTITIES = "no_discovered_entities"
    NO_MATCHING_ENTITIES = "no_matching_entities"
    NO_UNRESOLVED_ENTITIES = "no_unresolved_entities"
    NO_MATCHING_UNRESOLVED_ENTITIES = "no_matching_unresolved_entities"
    NOT_IMPLEMENTED = "not_implemented"
    DECK_SLOT_NOT_EMPTY = "deck_slot_not_empty"
    SUCCESS = "success"
    INTERNAL_ERROR = "internal_error"
    LABWARE_HOLDER_NOT_EMPTY = "labware_holder_occupied"
    LABWARE_HOLDER_EMPTY = "labware_holder_empty"
    PLATE_NOT_STACKABLE = "plate_not_stackable"


class ResolverResult(_TCodeResultReportBase):
    """Base class for results returned from the resolver submodule."""

    type: Literal["ResolverResult"] = "ResolverResult"
    code: ResolverCode

    @classmethod
    def ok(cls, message: str = "", details: dict | None = None) -> Self:
        """Create a successful result."""
        details = details or {}
        return cls(success=True, code=ResolverCode.SUCCESS, message=message, details=details)

    @classmethod
    def error(cls, code: ResolverCode, message: str, details: dict | None = None) -> Self:
        """Create a result containing an error. Enforces good exception practices through mandatory args."""
        details = details or {}
        return cls(success=False, code=code, message=message, details=details)


# Executor


class ExecutionCode(enum.StrEnum):
    """Domain-specific code returned from TCode execution.

    This code used in conjunction with the ResolutionResult object to return fine-grained
    resolution debugging info to the user.
    """

    SUCCESS = enum.auto()
    PIPETTE_TIP_DROPOFF_FAILURE = enum.auto()
    ROBOT_BOOT_STATE_FAILURE = enum.auto()
    ROBOT_ESTOPPED = enum.auto()
    INTERNAL_ERROR = enum.auto()


class ExecutionResult(_TCodeResultReportBase):
    """Base class for results returned from the tcode.servicer execution."""

    type: Literal["ExecutionResult"] = "ExecutionResult"
    code: ExecutionCode

    @classmethod
    def ok(cls, details: dict | None = None) -> Self:
        """Create a successful result."""
        details = details or {}
        return cls(success=True, code=ExecutionCode.SUCCESS, message="", details=details)

    @classmethod
    def error(cls, code: ExecutionCode, message: str, details: dict | None = None) -> Self:
        """Create a result containing an error. Enforces good exception practices through mandatory args."""
        details = details or {}
        return cls(success=False, code=code, message=message, details=details)

    def __repr__(self) -> str:
        """Concise string representation of object."""
        inner_str = "ok" if self.success else f"error, code={self.code}"
        return "ExecutionResult(" + inner_str + ")"


TCodeResultReport = Annotated[
    ValidatorError | SchedulerError | ResolverResult | ExecutionResult,
    Field(discriminator="type"),
]


class UnitsError(Exception):
    """Exception raised for errors in unit conversions."""
