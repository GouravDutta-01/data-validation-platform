import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Body, File, Form, UploadFile
from pydantic import BaseModel

from app.db import history
from app.mapping.normalizer import normalize_mapping
from app.mapping.parser import (
    MappingIssue,
    MappingParseError,
    parse_mapping_dict,
    parse_mapping_text,
)
from app.recon.executor import ReconReport, run_reconciliation_from_csv
from app.recon.sql_builder import build_reconciliation_plan

router = APIRouter(prefix="/reconciliation", tags=["reconciliation"])


class ReconQueryOut(BaseModel):
    check_type: str
    target_column: Optional[str] = None
    name: str
    sql: str


class ReconSqlResponse(BaseModel):
    valid: bool
    queries: list[ReconQueryOut] = []
    errors: list[MappingIssue] = []


class ReconRunResponse(BaseModel):
    valid: bool
    report: Optional[ReconReport] = None
    errors: list[MappingIssue] = []
    run_id: Optional[int] = None


@router.post("/generate-sql", response_model=ReconSqlResponse)
def generate_reconciliation_sql(payload: Any = Body(...)) -> ReconSqlResponse:
    try:
        nm = normalize_mapping(parse_mapping_dict(payload))
        plan = build_reconciliation_plan(nm)
    except MappingParseError as err:
        return ReconSqlResponse(valid=False, errors=err.issues)
    except ValueError as err:
        return ReconSqlResponse(
            valid=False, errors=[MappingIssue(location="key_columns", message=str(err))]
        )
    return ReconSqlResponse(
        valid=True,
        queries=[
            ReconQueryOut(
                check_type=q.check_type,
                target_column=q.target_column,
                name=q.name,
                sql=q.sql,
            )
            for q in plan
        ],
    )


@router.post("/run", response_model=ReconRunResponse)
def run_reconciliation_endpoint(
    mapping_json: str = Form(..., description="Mapping JSON as text"),
    source_file: UploadFile = File(..., description="Source CSV"),
    target_file: UploadFile = File(..., description="Target CSV"),
) -> ReconRunResponse:
    try:
        nm = normalize_mapping(parse_mapping_text(mapping_json))
    except MappingParseError as err:
        return ReconRunResponse(valid=False, errors=err.issues)

    with tempfile.TemporaryDirectory() as tmp:
        src_path = Path(tmp) / "source.csv"
        tgt_path = Path(tmp) / "target.csv"
        with open(src_path, "wb") as f:
            shutil.copyfileobj(source_file.file, f)
        with open(tgt_path, "wb") as f:
            shutil.copyfileobj(target_file.file, f)
        started = time.perf_counter()
        try:
            report = run_reconciliation_from_csv(nm, str(src_path), str(tgt_path))
        except Exception as exc:  # noqa: BLE001 - surface DuckDB/data errors to the user
            return ReconRunResponse(
                valid=False,
                errors=[MappingIssue(location="execution", message=str(exc))],
            )
        duration_ms = int((time.perf_counter() - started) * 1000)

    run_id: Optional[int] = None
    try:
        run_id = history.save_run(
            run_type="RECONCILIATION",
            mapping_name=report.mapping_name,
            status=report.status,
            duration_ms=duration_ms,
            summary={
                "total_checks": report.total_checks,
                "passed_checks": report.passed_checks,
                "failed_checks": report.failed_checks,
            },
            report=report.model_dump(),
            source_file=source_file.filename,
            target_file=target_file.filename,
        )
    except Exception:  # noqa: BLE001 - history must never break a run
        run_id = None
    return ReconRunResponse(valid=True, report=report, run_id=run_id)
