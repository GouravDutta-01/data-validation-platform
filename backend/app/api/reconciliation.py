from typing import Any, Optional

from fastapi import APIRouter, Body
from pydantic import BaseModel

from app.mapping.normalizer import normalize_mapping
from app.mapping.parser import MappingIssue, MappingParseError, parse_mapping_dict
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
