from typing import Literal

from pydantic import Field

from ....schemas.common.value_with_units import ValueWithUnits
from ....types import Matrix
from ..base.rt_message.v1 import BaseRTMessageV1


class JOG_CARTESIAN(BaseRTMessageV1):
    type: Literal["JOG_CARTESIAN"] = "JOG_CARTESIAN"
    schema_version: Literal[1] = 1

    robot_serial: str = Field(description="Serial number (not resolved ID) of robot to move")

    relative_pose: Matrix = Field(description="Pose to move to, relative to the current pose.")

    speed: ValueWithUnits | None = Field(
        default=None, description="Optional speed override applied only to this movement."
    )
