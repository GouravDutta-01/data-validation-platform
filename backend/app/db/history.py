import json
from datetime import datetime, timezone
from typing import Any, Optional

from app.db.database import get_connection

RUN_TYPES = ("TRANSFORMATION", "RECONCILIATION")


def save_run(
    run_type: str,
    mapping_name: str,
    status: str,
    duration_ms: int,
    summary: dict[str, Any],
    report: dict[str, Any],
    source_file: Optional[str] = None,
    target_file: Optional[str] = None,
) -> int:
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con = get_connection()
    try:
        cur = con.execute(
            "INSERT INTO runs (run_type, mapping_name, status, created_at, duration_ms, "
            "source_file, target_file, summary_json, report_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_type, mapping_name, status, created_at, duration_ms,
             source_file, target_file,
             json.dumps(summary, default=str), json.dumps(report, default=str)),
        )
        con.commit()
        return int(cur.lastrowid)
    finally:
        con.close()


def _summary_row(r: Any) -> dict[str, Any]:
    return {
        "id": r["id"],
        "run_type": r["run_type"],
        "mapping_name": r["mapping_name"],
        "status": r["status"],
        "created_at": r["created_at"],
        "duration_ms": r["duration_ms"],
        "source_file": r["source_file"],
        "target_file": r["target_file"],
        "summary": json.loads(r["summary_json"]),
    }


def list_runs(run_type: Optional[str] = None, limit: int = 50) -> list[dict[str, Any]]:
    limit = max(1, min(limit, 500))
    con = get_connection()
    try:
        if run_type:
            rows = con.execute(
                "SELECT * FROM runs WHERE run_type = ? ORDER BY id DESC LIMIT ?",
                (run_type, limit)).fetchall()
        else:
            rows = con.execute(
                "SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [_summary_row(r) for r in rows]
    finally:
        con.close()


def get_run(run_id: int) -> Optional[dict[str, Any]]:
    con = get_connection()
    try:
        r = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if r is None:
            return None
        out = _summary_row(r)
        out["report"] = json.loads(r["report_json"])
        return out
    finally:
        con.close()


def delete_run(run_id: int) -> bool:
    con = get_connection()
    try:
        cur = con.execute("DELETE FROM runs WHERE id = ?", (run_id,))
        con.commit()
        return cur.rowcount > 0
    finally:
        con.close()
