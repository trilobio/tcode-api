"""SILA_PROPERTY v1

.. note:: Written by Claude Opus 5.6.
"""

from typing import Literal

from pydantic import Field

from ..base.tcode_command.v1 import BaseTCodeCommandV1


class SILA_PROPERTY(BaseTCodeCommandV1):
    """Read a property of a SiLA 2 server once, from a module's queue.

    The value comes back in an ``EVT_SILA_RESPONSE``; see :mod:`tcode_api.rt_api`. To stream an
    observable property, use ``REQ_SILA_SUBSCRIBE`` instead.

    :raises ValidatorError: ``ValidatorErrorCode.ID_NOT_FOUND`` if ``module_id`` was not
        registered by an earlier ``REGISTER_MODULE``.
    """

    type: Literal["SILA_PROPERTY"] = "SILA_PROPERTY"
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

    property: str = Field(description="Identifier of the SiLA property.")

    proceed_despite_error: bool = Field(
        default=False,
        description=(
            "Whether to carry on if the property can't be read. The EVT_SILA_RESPONSE still says so."
        ),
    )
