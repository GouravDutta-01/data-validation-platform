import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Body, File, Form, UploadFile
from pydantic import BaseModel

from app.db import history
from app.engine.validator import ValidationReport, run_validation_from_csv
from app.mapping.normalizer import normalize_mapping
from app.mapping.parser import MappingIssue, MappingParseError, parse_mapping_dict, parse_mapping_text
from app.sqlgen.expected_query import build_expected_query

router = APIRouter(prefix="/transformation", tags=["transformation"])


class FieldSqlOut(BaseModel):
    target_column: str
    expression_sql: str


class GenerateSqlResponse(BaseModel):
    valid: bool
    expected_sql: Optional[str] = None
    fields: list[FieldSqlOut] = []
    errors: list[MappingIssue] = []


class ValidateResponse(BaseModel):
    valid: bool
    report: Optional[ValidationReport] = None
    errors: list[MappingIssue] = []
    run_id: Optional[int] = None


@router.post("/generate-sql", response_model=GenerateSqlResponse)
def generate_sql(payload: Any = Body(...)) -> GenerateSqlResponse:
    try:
        nm = normalize_mapping(parse_mapping_dict(payload))
        query = build_expected_query(nm)
    except MappingParseError as err:
        return GenerateSqlResponse(valid=False, errors=err.issues)
    return GenerateSqlResponse(
        valid=True,
        expected_sql=query.sql,
        fields=[FieldSqlOut(target_column=f.target_column, expression_sql=f.expression_sql)
                for f in query.fields],
    )


@router.post("/validate", response_model=ValidateResponse)
def validate(
    mapping_json: str = Form(..., description="Mapping JSON as text"),
    source_file: UploadFile = File(..., description="Source CSV"),
    target_file: UploadFile = File(..., description="Target CSV"),
) -> ValidateResponse:
    try:
        nm = normalize_mapping(parse_mapping_text(mapping_json))
    except MappingParseError as err:
        return ValidateResponse(valid=False, errors=err.issues)

    with tempfile.TemporaryDirectory() as tmp:
        src_path = Path(tmp) / "source.csv"
        tgt_path = Path(tmp) / "target.csv"
        with open(src_path, "wb") as f:
            shutil.copyfileobj(source_file.file, f)
        with open(tgt_path, "wb") as f:
            shutil.copyfileobj(target_file.file, f)
        started = time.perf_counter()
        try:
            report = run_validation_from_csv(nm, str(src_path), str(tgt_path))
        except Exception as exc:  # noqa: BLE001 - surface DuckDB/data errors to the user
            return ValidateResponse(
                valid=False,
                errors=[MappingIssue(location="execution", message=str(exc))],
            )
        duration_ms = int((time.perf_counter() - started) * 1000)

    run_id: Optional[int] = None
    try:
        run_id = history.save_run(
            run_type="TRANSFORMATION",
            mapping_name=report.mapping_name,
            status=report.status,
            duration_ms=duration_ms,
            summary={
                "source_rows": report.source_rows,
                "expected_rows": report.expected_rows,
                "target_rows": report.target_rows,
                "missing_in_target": report.missing_in_target,
                "extra_in_target": report.extra_in_target,
                "failed_fields": sum(1 for f in report.fields if f.status == "FAIL"),
                "total_fields": len(report.fields),
            },
            report=report.model_dump(),
            source_file=source_file.filename,
            target_file=target_file.filename,
        )
    except Exception:  # noqa: BLE001 - history must never break a validation
        run_id = None
    return ValidateResponse(valid=True, report=report, run_id=run_id)
