from pathlib import Path

import duckdb

from app.sqlgen.identifiers import quote_table


def load_csv(con: duckdb.DuckDBPyConnection, table: str, csv_path: str | Path) -> int:
    """Load a CSV as `table` (schema-qualified names are supported). Returns the row count."""
    if "." in table:
        schema = table.split(".")[0]
        con.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
    path = str(csv_path).replace("'", "''")
    con.execute(
        f"CREATE OR REPLACE TABLE {quote_table(table)} AS "
        f"SELECT * FROM read_csv_auto('{path}', header=true)"
    )
    return con.execute(f"SELECT COUNT(*) FROM {quote_table(table)}").fetchone()[0]
