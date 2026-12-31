"""BaseTCodeCommand v1."""

from abc import ABC

from pydantic import Field

from tcode_api.types import CommandID, generate_id

from ....base.schema_versioned_model.v1 import BaseSchemaVersionedModelV1
from ....common.docs import TypeField


class BaseTCodeCommandV1(BaseSchemaVersionedModelV1, ABC):
    """Base schema shared by all TCode commands in the TCODE discriminated union.

    NOTE: command_id, depends_on, and sync_group were added without a version migration. This
    shouldn't cause problems, except that if you run a new .tc file against an older `tcode-api`
    version, it'll silently drop `sync_group` and `depends_on`. I think this is quite unlikely.

    :raises ValidatorError: ``ValidatorErrorCode.INTERNAL_ERROR`` if any unexpected error occurs
        during validation. If this occurs, file an issue on
        https://github.com/trilobio/tcode-api/issues.
    """

    type: TypeField

    command_id: CommandID = Field(
        default_factory=generate_id,
        description="Identifier of this command, which other commands use to refer to it.",
    )
    depends_on: list[CommandID] = Field(
        default_factory=list,
        description=(
            "IDs of commands that must complete before this one runs. "
            "No effect on commands that don't run on a robot or module."
        ),
    )
    sync_group: list[CommandID] = Field(
        default_factory=list,
        description=(
            "IDs of peer commands that must be ready to run (or already have run) before this "
            "one runs. No effect on commands that don't run on a robot or module."
        ),
    )
