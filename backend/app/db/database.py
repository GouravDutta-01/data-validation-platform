import sqlite3
from pathlib import Path

# backend/data/dq_platform.db
DB_PATH = Path(__file__).resolve().parents[2] / "data" / "dq_platform.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_type      TEXT NOT NULL,
    mapping_name  TEXT NOT NULL,
    status        TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    duration_ms   INTEGER NOT NULL,
    source_file   TEXT,
    target_file   TEXT,
    summary_json  TEXT NOT NULL,
    report_json   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_runs_created ON runs (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_runs_type ON runs (run_type);
"""


def get_connection() -> sqlite3.Connection:
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = get_connection()
    try:
        con.executescript(SCHEMA)
        con.commit()
    finally:
        con.close()
