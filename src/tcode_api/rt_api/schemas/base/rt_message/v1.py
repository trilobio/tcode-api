"""BaseRTMessage v1."""

from abc import ABC

from .....schemas.base.schema_versioned_model.v1 import BaseSchemaVersionedModelV1
from .....schemas.common.docs import TypeField


class BaseRTMessageV1(BaseSchemaVersionedModelV1, ABC):
    """Base schema shared by all messages in the RTMessage discriminated union."""

    type: TypeField
