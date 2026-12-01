import sys
from dataclasses import dataclass
from typing import Optional

from app.mapping.normalized import NormalizedMapping
from app.mapping.normalizer import normalize_mapping
from app.mapping.parser import MappingParseError, parse_mapping_file
from app.recon.classifier import is_categorical_field, is_numeric_field
from app.sqlgen.expected_query import build_expected_query
from app.sqlgen.identifiers import column_ref, quote_ident, quote_table

SRC = quote_ident("recon_src")


@dataclass(frozen=True)
class ReconQuery:
    check_type: str  # ROW_COUNT, KEY, NUMERIC, CATEGORICAL, DISTRIBUTION
    target_column: Optional[str]
    name: str
    sql: str


def _with_source(nm: NormalizedMapping) -> str:
    expected = build_expected_query(nm).sql
    indented = "\n".join("  " + line for line in expected.splitlines())
    return f"WITH {SRC} AS (\n{indented}\n)"


def _row_count(nm: NormalizedMapping) -> ReconQuery:
    tgt = quote_table(nm.target.table)
    sql = (
        f"{_with_source(nm)}\n"
        f"SELECT\n"
        f"  (SELECT COUNT(*) FROM {SRC}) AS \"source_count\",\n"
        f"  (SELECT COUNT(*) FROM {tgt}) AS \"target_count\""
    )
    return ReconQuery("ROW_COUNT", None, "row_count", sql)


def _key_check(nm: NormalizedMapping) -> ReconQuery:
    tgt = quote_table(nm.target.table)
    keys = [k.target_column for k in nm.keys]
    key_list = ", ".join(quote_ident(k) for k in keys)
    on_clause = " AND ".join(
        f"{column_ref('s', k)} IS NOT DISTINCT FROM {column_ref('t', k)}" for k in keys
    )
    sql = (
        f"{_with_source(nm)}\n"
        f"SELECT\n"
        f"  (SELECT COUNT(*) FROM {SRC} AS \"s\" ANTI JOIN {tgt} AS \"t\" ON {on_clause}) "
        f"AS \"missing_in_target\",\n"
        f"  (SELECT COUNT(*) FROM {tgt} AS \"t\" ANTI JOIN {SRC} AS \"s\" ON {on_clause}) "
        f"AS \"extra_in_target\",\n"
        f"  (SELECT COUNT(*) FROM (SELECT {key_list} FROM {SRC} "
        f"GROUP BY {key_list} HAVING COUNT(*) > 1)) AS \"duplicate_keys_source\",\n"
        f"  (SELECT COUNT(*) FROM (SELECT {key_list} FROM {tgt} "
        f"GROUP BY {key_list} HAVING COUNT(*) > 1)) AS \"duplicate_keys_target\""
    )
    return ReconQuery("KEY", None, "key_reconciliation", sql)


def _metric_query(
    nm: NormalizedMapping, check_type: str, column: str, metrics: list[tuple[str, str]]
) -> ReconQuery:
    """metrics: (metric_name, aggregate template with {c} for the column)."""
    tgt = quote_table(nm.target.table)
    c = quote_ident(column)
    lines = []
    for metric, template in metrics:
        agg = template.format(c=c)
        lines.append(f"  (SELECT {agg} FROM {SRC}) AS {quote_ident('source_' + metric)}")
        lines.append(f"  (SELECT {agg} FROM {tgt}) AS {quote_ident('target_' + metric)}")
    sql = f"{_with_source(nm)}\nSELECT\n" + ",\n".join(lines)
    return ReconQuery(check_type, column, f"{check_type.lower()}_{column}", sql)


def _numeric_check(nm: NormalizedMapping, column: str) -> ReconQuery:
    metrics = [
        ("non_null", "COUNT({c})"),
        ("sum", "SUM({c})"),
        ("min", "MIN({c})"),
        ("max", "MAX({c})"),
        ("avg", "AVG({c})"),
    ]
    return _metric_query(nm, "NUMERIC", column, metrics)


def _categorical_check(nm: NormalizedMapping, column: str) -> ReconQuery:
    metrics = [
        ("distinct_count", "COUNT(DISTINCT {c})"),
        ("null_count", "COUNT(*) - COUNT({c})"),
    ]
    return _metric_query(nm, "CATEGORICAL", column, metrics)


def _distribution_check(nm: NormalizedMapping, column: str) -> ReconQuery:
    tgt = quote_table(nm.target.table)
    c = quote_ident(column)
    sql = (
        f"{_with_source(nm)},\n"
        f"\"src_dist\" AS (\n"
        f"  SELECT CAST({c} AS VARCHAR) AS \"value\", COUNT(*) AS \"cnt\"\n"
        f"  FROM {SRC} GROUP BY 1\n"
        f"),\n"
        f"\"tgt_dist\" AS (\n"
        f"  SELECT CAST({c} AS VARCHAR) AS \"value\", COUNT(*) AS \"cnt\"\n"
        f"  FROM {tgt} GROUP BY 1\n"
        f")\n"
        f"SELECT\n"
        f"  COALESCE(\"src_dist\".\"value\", \"tgt_dist\".\"value\") AS \"value\",\n"
        f"  COALESCE(\"src_dist\".\"cnt\", 0) AS \"source_count\",\n"
        f"  COALESCE(\"tgt_dist\".\"cnt\", 0) AS \"target_count\"\n"
        f"FROM \"src_dist\"\n"
        f"FULL OUTER JOIN \"tgt_dist\"\n"
        f"  ON \"src_dist\".\"value\" IS NOT DISTINCT FROM \"tgt_dist\".\"value\"\n"
        f"ORDER BY COALESCE(\"src_dist\".\"cnt\", 0) DESC, 1"
    )
    return ReconQuery("DISTRIBUTION", column, f"distribution_{column}", sql)


def build_reconciliation_plan(nm: NormalizedMapping) -> list[ReconQuery]:
    if not nm.keys:
        raise ValueError("reconciliation requires at least one key column in key_columns")

    plan = [_row_count(nm), _key_check(nm)]
    key_set = {k.target_column.lower() for k in nm.keys}

    for f in sorted(nm.fields, key=lambda x: x.position):
        if f.target_column.lower() in key_set:
            continue
        if is_numeric_field(f):
            plan.append(_numeric_check(nm, f.target_column))
        elif is_categorical_field(f):
            plan.append(_categorical_check(nm, f.target_column))
            plan.append(_distribution_check(nm, f.target_column))
    return plan


if __name__ == "__main__":
    # Usage (from backend/): python -m app.recon.sql_builder <mapping.json> [--sql]
    args = sys.argv[1:]
    if not args or len(args) > 2 or (len(args) == 2 and args[1] != "--sql"):
        print("Usage: python -m app.recon.sql_builder <mapping.json> [--sql]")
        sys.exit(2)
    try:
        plan = build_reconciliation_plan(normalize_mapping(parse_mapping_file(args[0])))
    except MappingParseError as err:
        print("INVALID mapping:")
        for issue in err.issues:
            print(f"  - {issue.location}: {issue.message}")
        sys.exit(1)
    print(f"{len(plan)} reconciliation queries generated")
    for q in plan:
        print(f"  {q.check_type:<13} {q.target_column or '-':<16} {q.name}")
        if len(args) == 2:
            print(q.sql)
            print()
