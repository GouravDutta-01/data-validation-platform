from app.mapping.normalized import NormalizedField
from app.mapping.schema import TransformationType

NUMERIC_TYPE_PREFIXES = (
    "DECIMAL", "NUMERIC", "INTEGER", "INT", "BIGINT", "SMALLINT",
    "TINYINT", "HUGEINT", "DOUBLE", "FLOAT", "REAL",
)

CATEGORICAL_TRANSFORMS = {
    TransformationType.DIRECT,
    TransformationType.UPPER,
    TransformationType.LOWER,
    TransformationType.TRIM,
    TransformationType.COALESCE,
    TransformationType.CONSTANT,
}


def is_numeric_field(field: NormalizedField) -> bool:
    t = field.transformation
    if t.type != TransformationType.CAST or not t.cast_type:
        return False
    return str(t.cast_type).strip().upper().startswith(NUMERIC_TYPE_PREFIXES)


def is_categorical_field(field: NormalizedField) -> bool:
    t = field.transformation
    if t.type in CATEGORICAL_TRANSFORMS:
        return True
    if t.type == TransformationType.CAST:
        return not is_numeric_field(field)
    return False
