from typing import Literal

from pydantic import Field

from ...location.location_as_labware_holder.v1 import LocationAsLabwareHolder
from ..base.robot_specific_tcode_command.v1 import BaseRobotSpecificTCodeCommandV1


class CALIBRATE_LABWARE_HOLDER(BaseRobotSpecificTCodeCommandV1):
    """Calibrate the position of a target labware holder (deck slot) on the target robot by probing.

    The robot must be holding a probe.

    :raises ValidatorError: ``ValidatorErrorCode.ID_NOT_FOUND`` if any of the following are true:
        * ``robot_id`` is not registered to a robot
        * The labware holder id referenced in ``location`` is not registered on the target robot

    :raises ValidatorError: ``ValidatorErrorCode.UNEXPECTED_TOOL`` if the targeted robot isn't
        holding a probe.
    """

    type: Literal["CALIBRATE_LABWARE_HOLDER"] = "CALIBRATE_LABWARE_HOLDER"
    schema_version: Literal[1] = 1
    location: LocationAsLabwareHolder = Field(
        description="The labware holder (probably a deck slot) to calibrate.",
    )
