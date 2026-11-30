from typing import Any, Optional

from fastapi import APIRouter, Body
from pydantic import BaseModel

from app.mapping.normalized import NormalizedMapping
from app.mapping.normalizer import normalize_mapping
from app.mapping.parser import MappingIssue, MappingParseError, parse_mapping_dict
from app.mapping.schema import Mapping

router = APIRouter(prefix="/mapping", tags=["mapping"])


class ParseResponse(BaseModel):
    valid: bool
    mapping: Optional[Mapping] = None
    errors: list[MappingIssue] = []


class NormalizeResponse(BaseModel):
    valid: bool
    normalized: Optional[NormalizedMapping] = None
    errors: list[MappingIssue] = []


@router.post("/parse", response_model=ParseResponse)
def parse_mapping(payload: Any = Body(...)) -> ParseResponse:
    try:
        mapping = parse_mapping_dict(payload)
    except MappingParseError as err:
        return ParseResponse(valid=False, errors=err.issues)
    return ParseResponse(valid=True, mapping=mapping)


@router.post("/normalize", response_model=NormalizeResponse)
def normalize(payload: Any = Body(...)) -> NormalizeResponse:
    try:
        normalized = normalize_mapping(parse_mapping_dict(payload))
    except MappingParseError as err:
        return NormalizeResponse(valid=False, errors=err.issues)
    return NormalizeResponse(valid=True, normalized=normalized)
