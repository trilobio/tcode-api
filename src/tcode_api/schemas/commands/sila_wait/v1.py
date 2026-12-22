"""SILA_WAIT v1

.. note:: Written by Claude Opus 5.6.
"""

from typing import Literal

from pydantic import Field

from tcode_api.types import CommandID

from ..base.tcode_command.v1 import BaseTCodeCommandV1


class SILA_WAIT(BaseTCodeCommandV1):
    """Wait until an observable SiLA command has finished.

    The SILA_COMMAND must have run already, so if it's in another module's queue, use
    ``depends_on``. Fails if the SiLA command did, unless that had ``ignore_external_error`` set.
    Never times out.

    :raises ValidatorError: ``ValidatorErrorCode.ID_NOT_FOUND`` if ``module_id`` was not
        registered by an earlier ``REGISTER_MODULE``.
    """

    type: Literal["SILA_WAIT"] = "SILA_WAIT"
    schema_version: Literal[1] = 1

    module_id: str = Field(
        description=(
            "TCode ID of the module whose queue to run in, "
            "assigned previously by the :class:``REGISTER_MODULE`` command."
        ),
    )

    sila_command_id: CommandID = Field(
        description="ID that the SILA_COMMAND was scheduled with. Not the SiLA UUID."
    )
