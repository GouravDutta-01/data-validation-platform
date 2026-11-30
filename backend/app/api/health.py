import sqlite3

import duckdb
from fastapi import APIRouter

from app.core.config import APP_NAME, APP_VERSION, SQLITE_PATH

router = APIRouter(tags=["health"])


def _check_duckdb() -> dict:
    try:
        con = duckdb.connect(database=":memory:")
        value = con.execute("SELECT 1 + 1 AS result").fetchone()[0]
        con.close()
        return {"ok": value == 2, "version": duckdb.__version__}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def _check_sqlite() -> dict:
    try:
        con = sqlite3.connect(SQLITE_PATH)
        value = con.execute("SELECT 1 + 1").fetchone()[0]
        con.close()
        return {"ok": value == 2, "version": sqlite3.sqlite_version, "path": str(SQLITE_PATH)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


@router.get("/health")
def health() -> dict:
    duck = _check_duckdb()
    lite = _check_sqlite()
    return {
        "status": "ok" if duck["ok"] and lite["ok"] else "degraded",
        "app": APP_NAME,
        "version": APP_VERSION,
        "duckdb": duck,
        "sqlite": lite,
    }
