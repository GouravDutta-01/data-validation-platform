import math
import sys
from decimal import Decimal
from typing import Any, Optional

import duckdb
from pydantic import BaseModel

from app.engine.loader import load_csv
from app.mapping.normalized import NormalizedMapping
from app.mapping.normalizer import normalize_mapping
from app.mapping.parser import MappingParseError, parse_mapping_file
from app.recon.sql_builder import ReconQuery, build_reconciliation_plan

SAMPLE_LIMIT = 20


class MetricDiff(BaseModel):
    metric: str
    source: Any = None
    target: Any = None
    difference: Optional[float] = None
    match: bool


class CheckResult(BaseModel):
    check_type: str
    target_column: Optional[str] = None
    name: str
    status: str  # PASS or FAIL
    metrics: list[MetricDiff] = []
    mismatch_count: int = 0
    mismatched_values: list[dict[str, Any]] = []


class ReconReport(BaseModel):
    mapping_name: str
    status: str  # PASS or FAIL
    total_checks: int
    passed_checks: int
    failed_checks: int
    checks: list[CheckResult]


def _to_py(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (int, float, str, bool)) or value is None:
        return value
    return str(value)


def _fetch(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict[str, Any]]:
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, (_to_py(v) for v in row))) for row in cur.fetchall()]


def _equal(a: Any, b: Any) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) \
            and not isinstance(a, bool) and not isinstance(b, bool):
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)
    return a == b


def _diff(a: Any, b: Any) -> Optional[float]:
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) \
            and not isinstance(a, bool) and not isinstance(b, bool):
        return float(b) - float(a)
    return None


def _pair_metrics(row: dict[str, Any]) -> list[MetricDiff]:
    """Pairs source_x with target_x columns from a single-row result."""
    metrics = []
    for key in row:
        if key.startswith("source_"):
            name = key[len("source_"):]
            tkey = "target_" + name
            if tkey in row:
                s, t = row[key], row[tkey]
                metrics.append(MetricDiff(
                    metric=name, source=s, target=t,
                    difference=_diff(s, t), match=_equal(s, t)))
    return metrics


def _evaluate(con: duckdb.DuckDBPyConnection, q: ReconQuery) -> CheckResult:
    rows = _fetch(con, q.sql)

    if q.check_type == "KEY":
        row = rows[0]
        metrics = [
            MetricDiff(metric=k, source=v, target=0, difference=float(0 - v),
                       match=(v == 0))
            for k, v in row.items()
        ]
        failed = any(not m.match for m in metrics)
        return CheckResult(check_type=q.check_type, target_column=q.target_column,
                           name=q.name, status="FAIL" if failed else "PASS",
                           metrics=metrics)

    if q.check_type == "DISTRIBUTION":
        mismatched = [r for r in rows if r["source_count"] != r["target_count"]]
        return CheckResult(
            check_type=q.check_type, target_column=q.target_column, name=q.name,
            status="FAIL" if mismatched else "PASS",
            mismatch_count=len(mismatched),
            mismatched_values=mismatched[:SAMPLE_LIMIT])

    # ROW_COUNT, NUMERIC, CATEGORICAL: single row of source_/target_ pairs
    metrics = _pair_metrics(rows[0])
    failed = any(not m.match for m in metrics)
    return CheckResult(
        check_type=q.check_type, target_column=q.target_column, name=q.name,
        status="FAIL" if failed else "PASS", metrics=metrics,
        mismatch_count=sum(1 for m in metrics if not m.match))


def run_reconciliation(
    con: duckdb.DuckDBPyConnection, nm: NormalizedMapping
) -> ReconReport:
    """Source and target tables must already exist in `con`."""
    plan = build_reconciliation_plan(nm)
    checks = [_evaluate(con, q) for q in plan]
    failed = sum(1 for c in checks if c.status == "FAIL")
    return ReconReport(
        mapping_name=nm.mapping_name,
        status="FAIL" if failed else "PASS",
        total_checks=len(checks),
        passed_checks=len(checks) - failed,
        failed_checks=failed,
        checks=checks,
    )


def run_reconciliation_from_csv(
    nm: NormalizedMapping, source_csv: str, target_csv: str
) -> ReconReport:
    con = duckdb.connect(database=":memory:")
    try:
        load_csv(con, nm.source.table, source_csv)
        load_csv(con, nm.target.table, target_csv)
        return run_reconciliation(con, nm)
    finally:
        con.close()


if __name__ == "__main__":
    # Usage (from backend/): python -m app.recon.executor <mapping.json> <source.csv> <target.csv>
    if len(sys.argv) != 4:
        print("Usage: python -m app.recon.executor <mapping.json> <source.csv> <target.csv>")
        sys.exit(2)
    try:
        nm = normalize_mapping(parse_mapping_file(sys.argv[1]))
    except MappingParseError as err:
        print("INVALID mapping:")
        for issue in err.issues:
            print(f"  - {issue.location}: {issue.message}")
        sys.exit(1)
    report = run_reconciliation_from_csv(nm, sys.argv[2], sys.argv[3])
    print(f"RECONCILIATION: {report.status}  ({report.mapping_name})")
    print(f"  checks: {report.total_checks} total, "
          f"{report.passed_checks} passed, {report.failed_checks} failed")
    for c in report.checks:
        print(f"  {c.status:<4} {c.check_type:<13} {c.target_column or '-':<16}")
        if c.status == "FAIL":
            for m in c.metrics:
                if not m.match:
                    print(f"         {m.metric}: source={m.source} target={m.target}")
            for v in c.mismatched_values[:3]:
                print(f"         value={v['value']!r} source={v['source_count']} "
                      f"target={v['target_count']}")
    sys.exit(0 if report.status == "PASS" else 1)
