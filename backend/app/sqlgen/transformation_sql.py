from app.mapping.normalized import NormalizedField
from app.mapping.schema import TransformationType
from app.sqlgen.identifiers import column_ref, literal


def build_field_expression(field: NormalizedField, source_alias: str) -> str:
    """Return the SQL expression (without the AS alias) for one target field."""
    t = field.transformation
    cols = [column_ref(source_alias, c) for c in field.source_columns]

    if t.type == TransformationType.DIRECT:
        return cols[0]
    if t.type == TransformationType.CONSTANT:
        return literal(t.constant)
    if t.type == TransformationType.UPPER:
        return f"UPPER({cols[0]})"
    if t.type == TransformationType.LOWER:
        return f"LOWER({cols[0]})"
    if t.type == TransformationType.TRIM:
        return f"TRIM({cols[0]})"
    if t.type == TransformationType.CAST:
        return f"CAST({cols[0]} AS {t.cast_type})"
    if t.type == TransformationType.CONCAT:
        sep = literal_str(t.separator)
        return f"CONCAT_WS({sep}, {', '.join(cols)})"
    if t.type == TransformationType.COALESCE:
        parts = list(cols)
        if t.default is not None:
            parts.append(literal(t.default))
        return f"COALESCE({', '.join(parts)})"
    if t.type == TransformationType.EXPRESSION:
        return f"({t.expression})"

    raise ValueError(f"unsupported transformation type '{t.type}'")


def literal_str(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"
