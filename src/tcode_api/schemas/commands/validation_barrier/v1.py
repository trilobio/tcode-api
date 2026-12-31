"""VALIDATION_BARRIER v1

.. note:: Written by Claude Opus 5.6.
"""

from typing import Literal

from pydantic import Field

from ..base.tcode_command.v1 import BaseTCodeCommandV1


class VALIDATION_BARRIER(BaseTCodeCommandV1):
    """Don't validate the commands behind this in its robot's or module's queue, or let them run.

    Usually, each command is validated when it's scheduled, against the state that the commands
    before it should lead to. This lets you keep the rest of a protocol in the queue while it doesn't
    make sense, e.g. while you swap tools partway through, and only later decide how to swap back.

    Reaching this pauses the fleet, and unpausing just pauses it again. To continue, clear the queues
    and reschedule what was behind this, which validates it. To make robots stop together, rather than
    partway through whatever they're doing, schedule one for each, in each other's ``sync_group``.

    Commands that act when they're scheduled, e.g. ``ADD_TOOL`` and ``CREATE_LABWARE``, can't be
    scheduled behind one.

    Set exactly one of ``robot_id`` and ``module_id``.

    :raises ValidatorError: ``ValidatorErrorCode.ID_NOT_FOUND`` if ``robot_id`` or ``module_id``
        isn't registered.

    :raises ValidatorError: ``ValidatorErrorCode.INVALID_EITHER_OR_PARAMETERS`` if not exactly one of
        them is set.
    """

    type: Literal["VALIDATION_BARRIER"] = "VALIDATION_BARRIER"
    schema_version: Literal[1] = 1

    robot_id: str | None = Field(
        default=None, description="TCode ID of the robot whose queue to run in."
    )
    module_id: str | None = Field(
        default=None, description="TCode ID of the module whose queue to run in."
    )
