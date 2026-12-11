You are generating a mapping JSON file for a deterministic SQL-based data-validation tool.
The tool's mapping schema is STRICT — unknown keys are rejected, and every rule below must be followed exactly.

OUTPUT: Valid JSON only, matching this schema:

{
  "mapping_name": "<string>",
  "version": "1.0",
  "description": "<string, optional>",
  "source": {
    "table": "<source table name>",
    "alias": "s",
    "filter": "<optional raw SQL condition, no WHERE keyword, no ; or comments or DDL/DML keywords>"
  },
  "target": {
    "table": "<target table name>",
    "alias": "t"
  },
  "key_columns": [
    { "source_column": "<name in source>", "target_column": "<name in target>" }
  ],
  "fields": [
    {
      "target_column": "<target column name>",
      "source_columns": ["<source column name(s), count depends on transformation type>"],
      "transformation": { "type": "<direct|constant|upper|lower|trim|cast|concat|coalesce|expression>", ... },
      "description": "<optional>"
    }
  ]
}

TRANSFORMATION RULES:
- direct/upper/lower/trim/cast: exactly 1 source_columns entry
- concat: 2+ source_columns, uses "separator"
- coalesce: 1+ source_columns, optional "value" default
- constant: 0 source_columns, requires "value"
- expression: raw SQL in "expression" (no ; comments or DDL/DML keywords), source_columns listed for lineage

Infer the transformation type per mapping sheet row from its description. Default to "direct"
if unclear. Do not invent column names not present in the sheet. Return ONLY the JSON.

Mapping sheet:
<PASTE ROWS HERE>

Source table: <SOURCE_TABLE_NAME>
Target table: <TARGET_TABLE_NAME>
Key column(s): <KEY_COLUMNS>
