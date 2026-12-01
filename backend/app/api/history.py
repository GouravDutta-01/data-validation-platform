from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.db import history

router = APIRouter(prefix="/history", tags=["history"])


class RunSummaryOut(BaseModel):
    id: int
    run_type: str
    mapping_name: str
    status: str
    created_at: str
    duration_ms: int
    source_file: Optional[str] = None
    target_file: Optional[str] = None
    summary: dict[str, Any] = {}


class RunDetailOut(RunSummaryOut):
    report: dict[str, Any] = {}


@router.get("/runs", response_model=list[RunSummaryOut])
def list_runs(
    run_type: Optional[str] = Query(None, description="TRANSFORMATION or RECONCILIATION"),
    limit: int = Query(50, ge=1, le=500),
) -> list[dict[str, Any]]:
    if run_type and run_type not in history.RUN_TYPES:
        raise HTTPException(status_code=400, detail="run_type must be TRANSFORMATION or RECONCILIATION")
    return history.list_runs(run_type, limit)


@router.get("/runs/{run_id}", response_model=RunDetailOut)
def get_run(run_id: int) -> dict[str, Any]:
    run = history.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.delete("/runs/{run_id}")
def delete_run(run_id: int) -> dict[str, bool]:
    if not history.delete_run(run_id):
        raise HTTPException(status_code=404, detail="Run not found")
    return {"deleted": True}
