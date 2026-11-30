import sys
from typing import Any, Optional

import duckdb
from pydantic import BaseModel

from app.engine.loader import load_csv
from app.mapping.normalized import NormalizedMapping
from app.mapping.normalizer import normalize_mapping
from app.mapping.parser import MappingParseError, parse_mapping_file
from app.sqlgen.expected_query import build_expected_query
from app.sqlgen.identifiers import column_ref, quote_ident, quote_table

SAMPLE_LIMIT = 20


class FieldResult(BaseModel):
    target_column: str
    compared_rows: int
    mismatch_count: int
    status: str  # PASS or FAIL
    samples: list[dict[str, Any]] = []


class ValidationReport(BaseModel):
    mapping_name: str
    status: str  # PASS or FAIL
    source_rows: int
    expected_rows: int
    target_rows: int
    missing_in_target: int
    extra_in_target: int
    duplicate_keys_expected: int
    duplicate_keys_target: int
    fields: list[FieldResult]
    sample_missing: list[dict[str, Any]] = []
    sample_extra: list[dict[str, Any]] = []
    error: Optional[str] = None


def _rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict[str, Any]]:
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    return [
        {n: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v))
         for n, v in zip(names, row)}
        for row in cur.fetchall()
    ]


def _count(con: duckdb.DuckDBPyConnection, sql: str) -> int:
    return con.execute(sql).fetchone()[0]


def validate_transformation(
    con: duckdb.DuckDBPyConnection, nm: NormalizedMapping
) -> ValidationReport:
    """Source and target tables must already exist in `con`."""
    if not nm.keys:
        raise ValueError("validation requires at least one key column in key_columns")

    query = build_expected_query(nm)
    con.execute(f"CREATE OR REPLACE TEMP TABLE expected_data AS {query.sql}")

    tgt = quote_table(nm.target.table)
    key_cols = [k.target_column for k in nm.keys]
    key_names = ", ".join(quote_ident(k) for k in key_cols)
    on_clause = " AND ".join(
        f"{column_ref('e', k)} IS NOT DISTINCT FROM {column_ref('t', k)}" for k in key_cols
    )

    source_rows = _count(con, f"SELECT COUNT(*) FROM {quote_table(nm.source.table)}")
    expected_rows = _count(con, "SELECT COUNT(*) FROM expected_data")
    target_rows = _count(con, f"SELECT COUNT(*) FROM {tgt}")

    dup_expected = _count(
        con,
        f"SELECT COUNT(*) FROM (SELECT {key_names} FROM expected_data "
        f"GROUP BY {key_names} HAVING COUNT(*) > 1)",
    )
    dup_target = _count(
        con,
        f"SELECT COUNT(*) FROM (SELECT {key_names} FROM {tgt} "
        f"GROUP BY {key_names} HAVING COUNT(*) > 1)",
    )

    missing_from = f"expected_data e ANTI JOIN {tgt} t ON {on_clause}"
    extra_from = f"{tgt} t ANTI JOIN expected_data e ON {on_clause}"
    missing = _count(con, f"SELECT COUNT(*) FROM {missing_from}")
    extra = _count(con, f"SELECT COUNT(*) FROM {extra_from}")
    sample_missing = _rows(
        con, f"SELECT {', '.join(column_ref('e', k) for k in key_cols)} FROM {missing_from} "
             f"ORDER BY 1 LIMIT {SAMPLE_LIMIT}")
    sample_extra = _rows(
        con, f"SELECT {', '.join(column_ref('t', k) for k in key_cols)} FROM {extra_from} "
             f"ORDER BY 1 LIMIT {SAMPLE_LIMIT}")

    matched_from = f"expected_data e JOIN {tgt} t ON {on_clause}"
    compared = _count(con, f"SELECT COUNT(*) FROM {matched_from}")

    field_results: list[FieldResult] = []
    key_set = {k.lower() for k in key_cols}
    for f in sorted(nm.fields, key=lambda x: x.position):
        col = f.target_column
        if col.lower() in key_set:
            continue
        cond = f"{column_ref('e', col)} IS DISTINCT FROM {column_ref('t', col)}"
        count = _count(con, f"SELECT COUNT(*) FROM {matched_from} WHERE {cond}")
        samples: list[dict[str, Any]] = []
        if count:
            key_select = ", ".join(
                f"{column_ref('e', k)} AS {quote_ident(k)}" for k in key_cols)
            samples = _rows(
                con,
                f"SELECT {key_select}, {column_ref('e', col)} AS expected, "
                f"{column_ref('t', col)} AS actual FROM {matched_from} "
                f"WHERE {cond} ORDER BY 1 LIMIT {SAMPLE_LIMIT}",
            )
        field_results.append(FieldResult(
            target_column=col, compared_rows=compared, mismatch_count=count,
            status="FAIL" if count else "PASS", samples=samples))

    failed = (missing or extra or dup_expected or dup_target
              or any(r.status == "FAIL" for r in field_results))
    return ValidationReport(
        mapping_name=nm.mapping_name, status="FAIL" if failed else "PASS",
        source_rows=source_rows, expected_rows=expected_rows, target_rows=target_rows,
        missing_in_target=missing, extra_in_target=extra,
        duplicate_keys_expected=dup_expected, duplicate_keys_target=dup_target,
        fields=field_results, sample_missing=sample_missing, sample_extra=sample_extra)


def run_validation_from_csv(
    nm: NormalizedMapping, source_csv: str, target_csv: str
) -> ValidationReport:
    con = duckdb.connect(database=":memory:")
    try:
        load_csv(con, nm.source.table, source_csv)
        load_csv(con, nm.target.table, target_csv)
        return validate_transformation(con, nm)
    finally:
        con.close()


if __name__ == "__main__":
    # Usage (from backend/): python -m app.engine.validator <mapping.json> <source.csv> <target.csv>
    if len(sys.argv) != 4:
        print("Usage: python -m app.engine.validator <mapping.json> <source.csv> <target.csv>")
        sys.exit(2)
    try:
        nm = normalize_mapping(parse_mapping_file(sys.argv[1]))
    except MappingParseError as err:
        print("INVALID mapping:")
        for issue in err.issues:
            print(f"  - {issue.location}: {issue.message}")
        sys.exit(1)
    report = run_validation_from_csv(nm, sys.argv[2], sys.argv[3])
    print(f"RESULT: {report.status}  ({report.mapping_name})")
    print(f"  rows: source={report.source_rows} expected={report.expected_rows} "
          f"target={report.target_rows}")
    print(f"  missing_in_target={report.missing_in_target} extra_in_target={report.extra_in_target} "
          f"dup_keys(expected/target)={report.duplicate_keys_expected}/{report.duplicate_keys_target}")
    for fr in report.fields:
        print(f"  {fr.status:<4} {fr.target_column:<16} mismatches={fr.mismatch_count}/{fr.compared_rows}")
        for s in fr.samples[:3]:
            print(f"         e.g. {s}")
    sys.exit(0 if report.status == "PASS" else 1)
