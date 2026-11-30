import re
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Strict identifiers: letters, digits, underscore. Table may be schema-qualified.
_COLUMN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_TABLE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$")


class TransformationType(str, Enum):
    DIRECT = "direct"
    CONSTANT = "constant"
    UPPER = "upper"
    LOWER = "lower"
    TRIM = "trim"
    CAST = "cast"
    CONCAT = "concat"
    COALESCE = "coalesce"
    EXPRESSION = "expression"


# Types that need exactly one source column.
_SINGLE_SOURCE = {
    TransformationType.DIRECT,
    TransformationType.UPPER,
    TransformationType.LOWER,
    TransformationType.TRIM,
    TransformationType.CAST,
}


class StrictModel(BaseModel):
    """Base: reject unknown keys so typos in mapping JSON are caught early."""

    model_config = ConfigDict(extra="forbid")


class DatasetRef(StrictModel):
    table: str = Field(..., description="Table name, optionally schema-qualified")
    alias: Optional[str] = None
    filter: Optional[str] = Field(
        default=None, description="Optional SQL WHERE condition (without the WHERE keyword)"
    )

    @field_validator("table")
    @classmethod
    def _check_table(cls, v: str) -> str:
        if not _TABLE_RE.match(v):
            raise ValueError(f"invalid table name '{v}'")
        return v

    @field_validator("alias")
    @classmethod
    def _check_alias(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not _COLUMN_RE.match(v):
            raise ValueError(f"invalid alias '{v}'")
        return v


class KeyColumn(StrictModel):
    source_column: str
    target_column: str

    @field_validator("source_column", "target_column")
    @classmethod
    def _check_col(cls, v: str) -> str:
        if not _COLUMN_RE.match(v):
            raise ValueError(f"invalid column name '{v}'")
        return v


class Transformation(StrictModel):
    type: TransformationType = TransformationType.DIRECT
    expression: Optional[str] = None      # for EXPRESSION
    value: Any = None                     # for CONSTANT, optional default for COALESCE
    target_type: Optional[str] = None     # for CAST, e.g. "DECIMAL(18,2)"
    separator: str = ""                   # for CONCAT

    @field_validator("type", mode="before")
    @classmethod
    def _lower_type(cls, v: Any) -> Any:
        return v.strip().lower() if isinstance(v, str) else v


class FieldMapping(StrictModel):
    target_column: str
    source_columns: list[str] = Field(default_factory=list)
    transformation: Transformation = Field(default_factory=Transformation)
    description: Optional[str] = None

    @field_validator("target_column")
    @classmethod
    def _check_target(cls, v: str) -> str:
        if not _COLUMN_RE.match(v):
            raise ValueError(f"invalid column name '{v}'")
        return v

    @field_validator("source_columns")
    @classmethod
    def _check_sources(cls, v: list[str]) -> list[str]:
        for col in v:
            if not _COLUMN_RE.match(col):
                raise ValueError(f"invalid column name '{col}'")
        return v

    @model_validator(mode="after")
    def _check_transformation_rules(self) -> "FieldMapping":
        t = self.transformation
        n = len(self.source_columns)

        if t.type in _SINGLE_SOURCE and n != 1:
            raise ValueError(f"'{t.type.value}' requires exactly 1 source column, got {n}")
        if t.type == TransformationType.CONCAT and n < 1:
            raise ValueError("'concat' requires at least 1 source column")
        if t.type == TransformationType.COALESCE and n < 1:
            raise ValueError("'coalesce' requires at least 1 source column")
        if t.type == TransformationType.CONSTANT:
            if n != 0:
                raise ValueError("'constant' must not have source columns")
            if "value" not in t.model_fields_set:
                raise ValueError("'constant' requires transformation.value")
        if t.type == TransformationType.CAST and not t.target_type:
            raise ValueError("'cast' requires transformation.target_type")
        if t.type == TransformationType.EXPRESSION:
            if not t.expression or not t.expression.strip():
                raise ValueError("'expression' requires transformation.expression")
        return self


class Mapping(StrictModel):
    mapping_name: str
    version: str = "1.0"
    description: Optional[str] = None
    source: DatasetRef
    target: DatasetRef
    key_columns: list[KeyColumn] = Field(default_factory=list)
    fields: list[FieldMapping] = Field(..., min_length=1)

    @model_validator(mode="after")
    def _check_mapping_rules(self) -> "Mapping":
        targets = [f.target_column for f in self.fields]
        seen: set[str] = set()
        dups: list[str] = []
        for name in targets:
            key = name.lower()
            if key in seen:
                dups.append(name)
            seen.add(key)
        if dups:
            raise ValueError(f"duplicate target_column(s): {sorted(set(dups))}")

        missing = [k.target_column for k in self.key_columns if k.target_column.lower() not in seen]
        if missing:
            raise ValueError(f"key_columns reference target columns not in fields: {missing}")
        return self
