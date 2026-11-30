from typing import Any, Optional

from fastapi import APIRouter, Body
from pydantic import BaseModel

from app.mapping.parser import MappingIssue, MappingParseError, parse_mapping_dict
from app.mapping.schema import Mapping

router = APIRouter(prefix="/mapping", tags=["mapping"])


class ParseResponse(BaseModel):
    valid: bool
    mapping: Optional[Mapping] = None
    errors: list[MappingIssue] = []


@router.post("/parse", response_model=ParseResponse)
def parse_mapping(payload: Any = Body(...)) -> ParseResponse:
    try:
        mapping = parse_mapping_dict(payload)
    except MappingParseError as err:
        return ParseResponse(valid=False, errors=err.issues)
    return ParseResponse(valid=True, mapping=mapping)
