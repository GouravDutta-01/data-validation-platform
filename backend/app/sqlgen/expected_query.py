import sys
from dataclasses import dataclass

from app.mapping.normalized import NormalizedMapping
from app.mapping.normalizer import normalize_mapping
from app.mapping.parser import MappingParseError, parse_mapping_file
from app.sqlgen.identifiers import quote_ident, quote_table
from app.sqlgen.transformation_sql import build_field_expression


@dataclass(frozen=True)
class FieldSql:
    target_column: str
    expression_sql: str


@dataclass(frozen=True)
class ExpectedQuery:
    sql: str
    fields: list[FieldSql]


def build_expected_query(nm: NormalizedMapping) -> ExpectedQuery:
    alias = nm.source.alias
    fields = [
        FieldSql(f.target_column, build_field_expression(f, alias))
        for f in sorted(nm.fields, key=lambda x: x.position)
    ]

    select_lines = [
        f"  {fs.expression_sql} AS {quote_ident(fs.target_column)}" for fs in fields
    ]
    lines = ["SELECT", ",\n".join(select_lines)]
    lines.append(f"FROM {quote_table(nm.source.table)} AS {quote_ident(alias)}")
    if nm.source.filter:
        lines.append(f"WHERE ({nm.source.filter})")

    return ExpectedQuery(sql="\n".join(lines), fields=fields)


if __name__ == "__main__":
    # Usage (from backend/): python -m app.sqlgen.expected_query samples/customer_mapping.json
    if len(sys.argv) != 2:
        print("Usage: python -m app.sqlgen.expected_query <mapping.json>")
        sys.exit(2)
    try:
        query = build_expected_query(normalize_mapping(parse_mapping_file(sys.argv[1])))
    except MappingParseError as err:
        print("INVALID mapping:")
        for issue in err.issues:
            print(f"  - {issue.location}: {issue.message}")
        sys.exit(1)
    print(query.sql)
