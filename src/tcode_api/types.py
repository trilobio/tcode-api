"""Shared types used across TCode API schemas."""

import base64
import uuid
from typing import Annotated, TypeAlias

from pydantic import Field

UnsanitizedFloat: TypeAlias = Annotated[
    float | int | str,
    Field(
        description=(
            "A float value that has not yet been sanitized. "
            "Can be a float, int, or string representation of a number."
        ),
    ),
]

Matrix: TypeAlias = Annotated[
    list[list[float]],
    Field(
        description=(
            "A 3D 4x4 transformation matrix represented in row-major order. "
            "Used to represent the position and orientation in 3D space."
        ),
    ),
]


def identity_transform() -> Matrix:
    """Generate an identity transform matrix."""
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def generate_id() -> str:
    """Generate a UUIDv4 and pack as a URL-safe base64 encoded string.

    :return: generated string. This string contains 122 bits of entropy, equivalent to UUIDv4
    """
    return base64.urlsafe_b64encode(uuid.uuid4().bytes)[:-2].decode("utf-8")


CommandID: TypeAlias = str  # Identifier specifically for TCode command
