import re
import sys
from typing import Any, Optional

from app.mapping.normalized import (
    NormalizedDataset,
    NormalizedField,
    NormalizedKey,
    NormalizedMapping,
    NormalizedTransformation,
    TypedValue,
    ValueKind,
)
from app.mapping.parser import MappingIssue, MappingParseError, parse_mapping_file
from app.mapping.schema import DatasetRef, Mapping, Transformation, TransformationType

DEFAULT_SOURCE_ALIAS = "s"
DEFAULT_TARGET_ALIAS = "t"

_CAST_RE = re.compile(
    r"^(VARCHAR|INTEGER|INT|BIGINT|SMALLINT|TINYINT|DOUBLE|FLOAT|REAL|BOOLEAN|"
    r"DATE|TIMESTAMP|TIME|DECIMAL|NUMERIC)\s*(\(\s*(\d+)\s*(?:,\s*(\d+)\s*)?\))?$",
    re.IGNORECASE,
)
_CAST_ALIASES = {"INT": "INTEGER", "NUMERIC": "DECIMAL"}

_FORBIDDEN_SQL_RE = re.compile(
    r"\b(drop|delete|insert|update|alter|create|attach|detach|copy|pragma|truncate|"
    r"install|load|export|call|grant|revoke)\b",
    re.IGNORECASE,
)


def _check_sql_fragment(text: str) -> Optional[str]:
    """Return an error message if the fragment looks unsafe, else None."""
    if ";" in text:
        return "must not contain ';'"
    if "--" in text or "/*" in text or "*/" in text:
        return "must not contain SQL comments"
    match = _FORBIDDEN_SQL_RE.search(text)
    if match:
        return f"contains forbidden keyword '{match.group(1).upper()}'"
    return None


def _canonical_cast_type(raw: str) -> Optional[str]:
    m = _CAST_RE.match(raw.strip())
    if not m:
        return None
    base = m.group(1).upper()
    base = _CAST_ALIASES.get(base, base)
    if m.group(2) is None:
        return base
    if m.group(4) is not None:
        return f"{base}({m.group(3)},{m.group(4)})"
    return f"{base}({m.group(3)})"


def _typed_value(value: Any) -> Optional[TypedValue]:
    """Classify a JSON scalar. Returns None if the value is not a scalar."""
    if value is None:
        return TypedValue(kind=ValueKind.NULL, value=None)
    if isinstance(value, bool):  # must be checked before int
        return TypedValue(kind=ValueKind.BOOLEAN, value=value)
    if isinstance(value, int):
        return TypedValue(kind=ValueKind.INTEGER, value=value)
    if isinstance(value, float):
        return TypedValue(kind=ValueKind.NUMBER, value=value)
    if isinstance(value, str):
        return TypedValue(kind=ValueKind.STRING, value=value)
    return None


def _normalize_transformation(
    t: Transformation, loc: str, issues: list[MappingIssue]
) -> NormalizedTransformation:
    out = NormalizedTransformation(type=t.type, separator=t.separator)

    if t.type == TransformationType.CONSTANT:
        tv = _typed_value(t.value)
        if tv is None:
            issues.append(MappingIssue(location=f"{loc}.transformation.value",
                                       message="constant must be a string, number, boolean, or null"))
        out.constant = tv

    elif t.type == TransformationType.COALESCE and "value" in t.model_fields_set:
        tv = _typed_value(t.value)
        if tv is None:
            issues.append(MappingIssue(location=f"{loc}.transformation.value",
                                       message="default must be a string, number, boolean, or null"))
        out.default = tv

    elif t.type == TransformationType.CAST:
        canonical = _canonical_cast_type(t.target_type or "")
        if canonical is None:
            issues.append(MappingIssue(location=f"{loc}.transformation.target_type",
                                       message=f"unsupported cast type '{t.target_type}'"))
        out.cast_type = canonical

    elif t.type == TransformationType.EXPRESSION:
        expr = (t.expression or "").strip()
        problem = _check_sql_fragment(expr)
        if problem:
            issues.append(MappingIssue(location=f"{loc}.transformation.expression", message=problem))
        out.expression = expr

    return out


def _normalize_dataset(
    ref: DatasetRef, default_alias: str, loc: str, issues: list[MappingIssue]
) -> NormalizedDataset:
    flt = ref.filter.strip() if ref.filter and ref.filter.strip() else None
    if flt:
        problem = _check_sql_fragment(flt)
        if problem:
            issues.append(MappingIssue(location=f"{loc}.filter", message=problem))
    return NormalizedDataset(table=ref.table, alias=ref.alias or default_alias, filter=flt)


def normalize_mapping(mapping: Mapping) -> NormalizedMapping:
    issues: list[MappingIssue] = []

    source = _normalize_dataset(mapping.source, DEFAULT_SOURCE_ALIAS, "source", issues)
    target = _normalize_dataset(mapping.target, DEFAULT_TARGET_ALIAS, "target", issues)
    if source.alias.lower() == target.alias.lower():
        issues.append(MappingIssue(location="(root)",
                                   message=f"source and target aliases must differ (both '{source.alias}')"))

    key_targets = {k.target_column.lower() for k in mapping.key_columns}
    fields: list[NormalizedField] = []
    for idx, f in enumerate(mapping.fields):
        fields.append(
            NormalizedField(
                position=idx,
                target_column=f.target_column,
                source_columns=list(f.source_columns),
                is_key=f.target_column.lower() in key_targets,
                transformation=_normalize_transformation(f.transformation, f"fields.{idx}", issues),
                description=f.description,
            )
        )

    keys = [NormalizedKey(source_column=k.source_column, target_column=k.target_column)
            for k in mapping.key_columns]

    # Ordered, de-duplicated (case-insensitive) list of every source column needed.
    required: list[str] = []
    seen: set[str] = set()
    for col in [k.source_column for k in keys] + [c for f in fields for c in f.source_columns]:
        if col.lower() not in seen:
            seen.add(col.lower())
            required.append(col)

    if issues:
        raise MappingParseError(issues)

    return NormalizedMapping(
        mapping_name=mapping.mapping_name,
        version=mapping.version,
        description=mapping.description,
        source=source,
        target=target,
        keys=keys,
        fields=fields,
        required_source_columns=required,
    )


if __name__ == "__main__":
    # Usage (from backend/): python -m app.mapping.normalizer samples/customer_mapping.json
    if len(sys.argv) != 2:
        print("Usage: python -m app.mapping.normalizer <mapping.json>")
        sys.exit(2)
    try:
        nm = normalize_mapping(parse_mapping_file(sys.argv[1]))
    except MappingParseError as err:
        print("INVALID mapping:")
        for issue in err.issues:
            print(f"  - {issue.location}: {issue.message}")
        sys.exit(1)
    print(f"NORMALIZED: {nm.mapping_name} v{nm.version}")
    print(f"  source: {nm.source.table} AS {nm.source.alias}  filter={nm.source.filter}")
    print(f"  target: {nm.target.table} AS {nm.target.alias}")
    print(f"  required source columns: {nm.required_source_columns}")
    for f in nm.fields:
        tr = f.transformation
        extra = tr.cast_type or tr.expression or (tr.constant.value if tr.constant else None) \
            or (tr.default.value if tr.default else None)
        print(f"  [{f.position}] {f.target_column:<16} {tr.type.value:<10} key={f.is_key!s:<5} extra={extra}")
