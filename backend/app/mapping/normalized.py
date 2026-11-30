from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel

from app.mapping.schema import TransformationType


class ValueKind(str, Enum):
    STRING = "string"
    INTEGER = "integer"
    NUMBER = "number"
    BOOLEAN = "boolean"
    NULL = "null"


class TypedValue(BaseModel):
    kind: ValueKind
    value: Any = None


class NormalizedTransformation(BaseModel):
    type: TransformationType
    expression: Optional[str] = None
    constant: Optional[TypedValue] = None   # CONSTANT
    default: Optional[TypedValue] = None    # COALESCE fallback
    cast_type: Optional[str] = None         # CAST, canonical upper-case
    separator: str = ""                     # CONCAT


class NormalizedField(BaseModel):
    position: int
    target_column: str
    source_columns: list[str]
    is_key: bool
    transformation: NormalizedTransformation
    description: Optional[str] = None


class NormalizedKey(BaseModel):
    source_column: str
    target_column: str


class NormalizedDataset(BaseModel):
    table: str
    alias: str
    filter: Optional[str] = None


class NormalizedMapping(BaseModel):
    mapping_name: str
    version: str
    description: Optional[str] = None
    source: NormalizedDataset
    target: NormalizedDataset
    keys: list[NormalizedKey]
    fields: list[NormalizedField]
    required_source_columns: list[str]
