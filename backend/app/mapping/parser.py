import json
import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from app.mapping.schema import Mapping


class MappingIssue(BaseModel):
    location: str
    message: str


class MappingParseError(Exception):
    """Raised when mapping JSON is malformed or fails validation."""

    def __init__(self, issues: list[MappingIssue]):
        self.issues = issues
        super().__init__("; ".join(f"{i.location}: {i.message}" for i in issues))


def _issues_from_validation_error(exc: ValidationError) -> list[MappingIssue]:
    issues: list[MappingIssue] = []
    for err in exc.errors():
        location = ".".join(str(p) for p in err["loc"]) or "(root)"
        message = err["msg"]
        if message.startswith("Value error, "):
            message = message[len("Value error, "):]
        issues.append(MappingIssue(location=location, message=message))
    return issues


def parse_mapping_dict(data: Any) -> Mapping:
    if not isinstance(data, dict):
        raise MappingParseError(
            [MappingIssue(location="(root)", message="mapping must be a JSON object")]
        )
    try:
        return Mapping.model_validate(data)
    except ValidationError as exc:
        raise MappingParseError(_issues_from_validation_error(exc)) from exc


def parse_mapping_text(text: str) -> Mapping:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MappingParseError(
            [MappingIssue(location=f"line {exc.lineno}, column {exc.colno}", message=exc.msg)]
        ) from exc
    return parse_mapping_dict(data)


def parse_mapping_file(path: str | Path) -> Mapping:
    return parse_mapping_text(Path(path).read_text(encoding="utf-8"))


if __name__ == "__main__":
    # Usage (from backend/): python -m app.mapping.parser samples/customer_mapping.json
    if len(sys.argv) != 2:
        print("Usage: python -m app.mapping.parser <mapping.json>")
        sys.exit(2)
    try:
        mapping = parse_mapping_file(sys.argv[1])
    except MappingParseError as err:
        print("INVALID mapping:")
        for issue in err.issues:
            print(f"  - {issue.location}: {issue.message}")
        sys.exit(1)
    print(f"VALID mapping: {mapping.mapping_name} v{mapping.version}")
    print(f"  source: {mapping.source.table}")
    print(f"  target: {mapping.target.table}")
    print(f"  keys:   {[k.target_column for k in mapping.key_columns]}")
    print(f"  fields: {len(mapping.fields)}")
    for f in mapping.fields:
        print(f"    - {f.target_column} <= {f.transformation.type.value}({', '.join(f.source_columns)})")
