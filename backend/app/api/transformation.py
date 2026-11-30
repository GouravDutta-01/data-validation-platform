from typing import Any, Optional

from fastapi import APIRouter, Body
from pydantic import BaseModel

from app.mapping.normalizer import normalize_mapping
from app.mapping.parser import MappingIssue, MappingParseError, parse_mapping_dict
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
