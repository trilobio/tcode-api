from abc import ABC

from ..rt_message.v1 import BaseRTMessageV1


class BaseRobotSerialCommandV1(BaseRTMessageV1, ABC):
    robot_serial: str
