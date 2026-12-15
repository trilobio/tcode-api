from typing import Literal

from pydantic import Field

from ..base.rt_message.v1 import BaseRTMessageV1


class ACQUIRE_LOCKS(BaseRTMessageV1):
    """RTService command to (try to) acquire robots' movement locks."""
    type: Literal["ACQUIRE_LOCKS"] = "ACQUIRE_LOCKS"
    schema_version: Literal[1] = 1

    robot_serials: list[str] = Field(
        description="Serial numbers (not resolved ID's) of robots to lock"
    )
