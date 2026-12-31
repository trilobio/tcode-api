"""VALIDATION_BARRIER v1

.. note:: Written by Claude Opus 5.6.
"""

from typing import Literal

from pydantic import Field

from ..base.tcode_command.v1 import BaseTCodeCommandV1


class VALIDATION_BARRIER(BaseTCodeCommandV1):
    """Don't validate the commands after this until it runs.

    Usually, each command is validated when it's scheduled, against the state that the commands
    before it should lead to. This lets you schedule commands that don't make sense yet, e.g. to swap
    tools partway through a protocol, and only later decide how to swap back.

    When it runs, it validates everything up to the next barrier. If that fails, so does this, and it
    stays in its queue, so you can fix the problem and unpause to try again. It doesn't pause
    otherwise; for that, put a ``PAUSE`` before it.

    Schedule one for every robot and module, all in the same batch, with each one's ``sync_group``
    naming the others. Set exactly one of ``robot_id`` and ``module_id``.

    Commands that act when they're scheduled, e.g. ``ADD_TOOL`` and ``CREATE_LABWARE``, can't come
    after a barrier that hasn't run.

    :raises ValidatorError: ``ValidatorErrorCode.ID_NOT_FOUND`` if ``robot_id`` or ``module_id``
        isn't registered.

    :raises ValidatorError: ``ValidatorErrorCode.INVALID_EITHER_OR_PARAMETERS`` if not exactly one of
        them is set.

    :raises ValidatorError: ``ValidatorErrorCode.INVALID_SYNC_GROUP`` if there isn't one for every
        robot and module.
    """

    type: Literal["VALIDATION_BARRIER"] = "VALIDATION_BARRIER"
    schema_version: Literal[1] = 1

    robot_id: str | None = Field(
        default=None, description="TCode ID of the robot whose queue to run in."
    )
    module_id: str | None = Field(
        default=None, description="TCode ID of the module whose queue to run in."
    )
