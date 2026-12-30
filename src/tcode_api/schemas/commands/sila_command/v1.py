"""SILA_COMMAND v1

.. note:: Written by Claude Opus 5.6.
"""

from typing import Literal

from pydantic import Field, JsonValue

from ..base.tcode_command.v1 import BaseTCodeCommandV1


class SILA_COMMAND(BaseTCodeCommandV1):
    """Run a command on a SiLA 2 server, from a module's queue.

    The response comes back in an ``EVT_SILA_RESPONSE``; see :mod:`tcode_api.rt_api`.

    An unobservable command is finished when the SiLA server responds. An observable one is
    finished as soon as it has started; use :class:``SILA_WAIT`` to wait for the rest.

    If this fails, the SiLA server may have run the command anyway, e.g. if it timed out. So,
    unlike other TCode commands, resuming doesn't run it again if it was already sent; it fails
    instead, even if ``proceed_despite_error`` is set. To continue, clear the schedule, and then
    reschedule this command if you do want to send it again.

    :raises ValidatorError: ``ValidatorErrorCode.ID_NOT_FOUND`` if ``module_id`` was not
        registered by an earlier ``REGISTER_MODULE``.
    """

    type: Literal["SILA_COMMAND"] = "SILA_COMMAND"
    schema_version: Literal[1] = 1

    module_id: str = Field(
        description=(
            "TCode ID of the module whose queue to run in, "
            "assigned previously by the :class:``REGISTER_MODULE`` command."
        ),
    )

    address: str = Field(description="Hostname or IP address, as seen from the servicer.")

    port: int

    feature: str = Field(
        description="Identifier, e.g. 'GreetingProvider', or fully qualified identifier, e.g. "
        "'org.silastandard/examples/GreetingProvider/v1'."
    )

    command: str = Field(description="Identifier of the SiLA command.")

    parameters: dict[str, JsonValue] = Field(
        default_factory=dict,
        description="Represented in JSON as :mod:`tcode_api.rt_api` describes.",
    )

    data_types: dict[str, JsonValue] = Field(
        default_factory=dict,
        description=(
            "SiLA types of any parameters that are ambiguous, i.e. those that the feature definition says are Any. Without this, we can't tell if e.g. 'nan' is a String or a Real. See :mod:`tcode_api.rt_api` for the SiLA <-> JSON correspondence."
        ),
    )

    proceed_despite_error: bool = Field(
        default=False,
        description=(
            "Whether to carry on if the SiLA command fails, now or by the time of a SILA_WAIT. "
            "If it fails now, the EVT_SILA_RESPONSE still says so."
        ),
    )
