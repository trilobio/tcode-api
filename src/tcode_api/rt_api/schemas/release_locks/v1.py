from typing import Literal

from pydantic import Field

from ..base.rt_message.v1 import BaseRTMessageV1


class RELEASE_LOCKS(BaseRTMessageV1):
    """RTService command to release robots' movement locks."""
    type: Literal["RELEASE_LOCKS"] = "RELEASE_LOCKS"
    schema_version: Literal[1] = 1

    robot_serials: list[str] = Field(
        description="Serial numbers (not resolved ID's) of robots to unlock"
    )
