import math

from app.mapping.normalized import TypedValue, ValueKind


def quote_ident(name: str) -> str:
    """Double-quote an identifier, escaping embedded quotes."""
    return '"' + name.replace('"', '""') + '"'


def quote_table(name: str) -> str:
    """Quote a possibly schema-qualified table name: schema.table."""
    return ".".join(quote_ident(part) for part in name.split("."))


def column_ref(alias: str, column: str) -> str:
    return f"{quote_ident(alias)}.{quote_ident(column)}"


def literal(tv: TypedValue) -> str:
    """Render a typed value as a SQL literal."""
    if tv.kind == ValueKind.NULL:
        return "NULL"
    if tv.kind == ValueKind.BOOLEAN:
        return "TRUE" if tv.value else "FALSE"
    if tv.kind == ValueKind.INTEGER:
        return str(int(tv.value))
    if tv.kind == ValueKind.NUMBER:
        if not math.isfinite(tv.value):
            raise ValueError("non-finite numbers are not supported")
        return repr(float(tv.value))
    escaped = str(tv.value).replace("'", "''")
    return f"'{escaped}'"
