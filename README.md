# Data Validation Platform

Mapping-driven **transformation validation** and **source-to-target reconciliation** for ETL pipelines. Two independent engines share one mapping parser and one metadata layer. Everything is deterministic SQL executed in DuckDB, with no LLM in the validation path.

**Stack:** FastAPI, Pydantic v2, DuckDB, SQLite, React, TypeScript, Vite, Material UI. A single-file HTML demo is also included.

---

## 1. What it does

| Engine | Question it answers | Output |
|---|---|---|
| Transformation Validation | Does the target contain what the mapping says it should? | Expected SQL, plus a field-by-field comparison of expected and actual target |
| Reconciliation | Do the source and target agree in aggregate and by key? | Row count, key, numeric, categorical and distribution checks |

Both engines read the same **mapping JSON**, which is the single source of truth.

---

## 2. Architecture

```mermaid
flowchart LR
  UI["React UI or HTML demo"] --> API["FastAPI routers"]
  API --> MP["Mapping parser and normalizer"]
  MP --> TG["Transformation SQL generator"]
  MP --> RG["Reconciliation SQL builder"]
  TG --> EX["DuckDB execution"]
  RG --> EX
  CSV["Source and target CSV uploads"] --> EX
  EX --> RP["Report"]
  RP --> DB[("SQLite run history")]
  RP --> UI
```

### Layers

| Layer | Folder | Responsibility |
|---|---|---|
| App entry | `backend/app/main.py` | Calls `init_db()`, adds CORS, includes the routers under `/api`, mounts `/demo` |
| API | `backend/app/api` | Routers: health, mapping, transformation, reconciliation, history. Request validation and error mapping |
| Core | `backend/app/core` | Config: app name, version, CORS origins |
| Mapping | `backend/app/mapping` | Pydantic schema, parser and normalizer (shared by both engines) |
| SQL generation | `backend/app/sqlgen` | Identifier quoting, field expressions, expected query |
| Transformation engine | `backend/app/engine` | Loads CSVs into DuckDB, runs the expected SQL, compares results |
| Reconciliation engine | `backend/app/recon` | Classifies fields, builds check queries, evaluates pass or fail |
| Persistence | `backend/app/db` | SQLite run history (`backend/data/dq_platform.db`, git-ignored) |
| Frontend | `frontend/src` | Transformation, Reconciliation and History pages |
| Demo | `backend/demo/index.html` | Zero-Node UI served at `/demo/` |

---

## 3. Core logic

### 3.1 Mapping file
A mapping declares the source table, the target table, the key column(s), an optional source filter, and a list of target fields. Each field has `source_columns` and a `transformation`.

**Parsing and validation**
- The schema is strict. Unknown keys are rejected.
- Names must match `^[A-Za-z_][A-Za-z0-9_]*$`. Table names may be qualified (`schema.table`).
- `direct`, `upper`, `lower`, `trim` and `cast` need exactly one source column.
- Duplicate target columns are rejected, and every key column must exist in `fields`.
- The parser accepts JSON text, a dict or a file. A JSON syntax error reports the line and column.
- A bad mapping returns `valid: false` with a list of errors, and the engines are never run.

**Normalization**
- Default aliases are `s` (source) and `t` (target). They must differ.
- Cast types are checked against an allow-list and canonicalized (`INT` becomes `INTEGER`, `NUMERIC` becomes `DECIMAL`). Precision is kept, for example `DECIMAL(18,2)`.
- Allowed cast types: VARCHAR, INTEGER, INT, BIGINT, SMALLINT, TINYINT, DOUBLE, FLOAT, REAL, BOOLEAN, DATE, TIMESTAMP, TIME, DECIMAL, NUMERIC.
- Constants and coalesce defaults become typed values: null, boolean, integer, number or string.
- `required_source_columns` is built as a de-duplicated, case-insensitive list.

**Supported transformation types (full set)**

| Type | Example result |
|---|---|
| direct | `"s"."customer_id"` |
| constant | `'CRM'` |
| upper / lower / trim | `UPPER("s"."country")`, `LOWER("s"."email")`, `TRIM("s"."city")` |
| cast | `CAST("s"."balance_str" AS DECIMAL(18,2))` |
| concat | `CONCAT_WS(' ', "s"."first_name", "s"."last_name")` |
| coalesce | `COALESCE("s"."status", 'UNKNOWN')` |
| expression | `(credit_limit * 2)` |

**SQL fragment check.** The `filter` and `expression` values are raw SQL. They are checked before use. The check rejects `;`, SQL comments (`--`, `/* */`) and these keywords: drop, delete, insert, update, alter, create, attach, detach, copy, pragma, truncate, install, load, export, call, grant, revoke. This is a keyword denylist that reduces risk. It is **not a sandbox**, so only run mappings you trust.

### 3.2 Expected SQL (deterministic)
Each field's transformation becomes one SQL expression. The expressions are assembled, ordered by field position, into a single query:

```sql
SELECT <expr> AS "<target>", ... FROM <source table> AS "<alias>" WHERE (<filter>)
```

The `WHERE` clause appears only when the mapping has a filter (for example `WHERE (is_deleted = 0)`). All identifiers are quoted, with embedded quotes doubled. Table names are split on `.` and each part is quoted. String literals escape single quotes, and non-finite floats raise an error. The same mapping always produces the same SQL, and a test enforces this.

### 3.3 Transformation validation
1. Load the source and target CSVs into an in-memory DuckDB with `read_csv_auto(path, header=true)`. The table names come from the mapping, and a schema is created first if a name is qualified.
2. Materialize the expected SQL as the temp table `expected_data`.
3. Count the source, expected and target rows, and find duplicate keys on both sides (`GROUP BY keys HAVING COUNT(*) > 1`).
4. Find missing and extra rows with anti-joins on the key, using `IS NOT DISTINCT FROM`.
5. Join the matched rows and count mismatches for each non-key field with `IS DISTINCT FROM`. Each field keeps up to 20 samples (key, expected value, actual value).
6. The overall status is **FAIL** if there are missing rows, extra rows, duplicate keys on either side, or any failed field. Otherwise it is **PASS**.

If the files are swapped or the schema doesn't match, DuckDB raises an error. The API returns it as an execution error (`location="execution"`), not a crash.

> CSV column types come from DuckDB's type inference. For example, an ID with leading zeros can be read as a number.

### 3.4 Reconciliation checks
The expected query is wrapped in a CTE named `recon_src`. Every check compares `recon_src` with the target table.

**Field classification**
- **Numeric:** the transformation is `cast` and the cast type is DECIMAL, NUMERIC, INTEGER, INT, BIGINT, SMALLINT, TINYINT, HUGEINT, DOUBLE, FLOAT or REAL.
- **Categorical:** `direct`, `upper`, `lower`, `trim`, `coalesce`, `constant`, or a `cast` to a non-numeric type. A `direct` numeric column (such as an integer ID) counts as categorical.
- `concat` and `expression` fields are in neither group and get no checks.

**Checks**

| Check | Applies to | What it computes | Pass rule |
|---|---|---|---|
| `row_count` | Whole table | `source_count`, `target_count` | Counts match |
| `key_reconciliation` | Whole table | `missing_in_target`, `extra_in_target`, `duplicate_keys_source`, `duplicate_keys_target` | All four are 0 |
| `numeric_<col>` | Numeric non-key fields | Non-null count, sum, min, max, avg on both sides | Each pair matches within tolerance |
| `categorical_<col>` | Categorical non-key fields | Distinct count and null count on both sides | Each pair matches |
| `distribution_<col>` | Categorical non-key fields | Value frequencies on both sides, joined with a `FULL OUTER JOIN` so one-sided values still show up | No value has differing counts (up to 20 mismatches reported) |

Numbers are compared with `math.isclose` (relative and absolute tolerance 1e-9). Each metric pair is recorded as a `MetricDiff` with the difference and a match flag. The overall status is FAIL if any check fails. The sample mapping produces 13 checks, which are the same as 13 queries: 1 row count, 1 key, 1 numeric, 5 categorical and 5 distribution.

### 3.5 Run history
Each run is stored in the SQLite table `runs` with `run_type`, `mapping_name`, `status`, `created_at` (UTC), `duration_ms`, `source_file`, `target_file`, `summary_json` and `report_json`. Indexes sit on `created_at DESC` and `run_type`. The database directory is created at startup.

- Transformation summary: `source_rows`, `expected_rows`, `target_rows`, `missing_in_target`, `extra_in_target`, `failed_fields`, `total_fields`.
- Reconciliation summary: `total_checks`, `passed_checks`, `failed_checks`.
- Saving history is wrapped in its own `try/except`. If it fails, the validation result is still returned, with `run_id` set to `null`.
- `list_runs` clamps `limit` to 1–500. `get_run` returns the full report. `delete_run` reports whether a row was deleted.

---

## 4. API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Liveness check |
| POST | `/api/mapping/parse` | Validate a mapping, return the parsed mapping or errors |
| POST | `/api/mapping/normalize` | Return the normalized mapping |
| POST | `/api/transformation/generate-sql` | Mapping JSON in, `expected_sql` and per-field `expression_sql` out |
| POST | `/api/transformation/validate` | Multipart: `mapping_json`, `source_file`, `target_file` |
| POST | `/api/reconciliation/generate-sql` | Mapping JSON in, check plan out (`check_type`, `target_column`, `name`, `sql` per query) |
| POST | `/api/reconciliation/run` | Multipart: `mapping_json`, `source_file`, `target_file` |
| GET | `/api/history/runs` | List runs. Optional `run_type` filter and `limit` (1–500, default 50) |
| GET | `/api/history/runs/{id}` | Run detail. Returns 404 if not found |
| DELETE | `/api/history/runs/{id}` | Delete a run. Returns 404 if not found |

Interactive docs: http://127.0.0.1:8000/docs

---

## 5. Setup

### Backend (Windows PowerShell)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
On macOS or Linux, activate with `source .venv/bin/activate`.

### Option A: HTML demo (no Node needed)
Open http://127.0.0.1:8000/demo/ (keep the trailing slash). Upload the mapping and the two CSVs from `backend/samples`.

### Option B: React frontend
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173

---

## 6. Sample data and expected results
`backend/samples` contains a mapping, a source CSV and a target CSV. The target has **deliberate defects**:
- a wrong email for customer 3
- a wrong balance for customer 4
- an extra row, customer 99, that isn't in the source

So both engines report **FAIL** on the samples, and that is the correct result. The integration tests assert it. Don't "fix" the samples unless you update the tests.

---

## 7. Testing and benchmark
```powershell
python -m pytest -v
python -m scripts.benchmark 20000
```
- Integration tests (`backend/tests/test_integration.py`) cover health, SQL generation, determinism, bad mappings, defect detection, swapped files and the history lifecycle.
- The benchmark replicates the samples, so 20000 gives about 100,000 rows per side. On one laptop, transformation took about 0.44s and reconciliation about 0.38s. These times are approximate and depend on the machine. The benchmark measures speed only, so `status=FAIL` there is expected, because the defects are replicated.

---

## 8. Project layout
```
backend/
  app/
    api/       health, mapping, transformation, reconciliation, history routers
    core/      config (app name, version, CORS origins)
    mapping/   schema, parser, normalizer
    sqlgen/    identifiers, transformation_sql, expected_query
    engine/    loader, validator
    recon/     classifier, sql_builder, executor
    db/        database (init), history
    main.py    FastAPI app, router includes, /demo mount
  demo/        index.html
  samples/     mapping and CSVs with deliberate defects
  scripts/     benchmark
  tests/       conftest.py, test_integration.py
frontend/      React, TypeScript, Vite, MUI
```

---

## 9. Design decisions
- **One mapping, two engines.** There is no duplicated parsing logic, and the engines can't disagree about the mapping.
- **Deterministic SQL.** Results are reproducible, auditable and unit-testable.
- **DuckDB.** It is in-process, reads CSVs directly and is fast on analytic queries, so there is no server to run.
- **Null-safe comparisons.** `IS NOT DISTINCT FROM` for joins and `IS DISTINCT FROM` for mismatches, so NULLs can't hide differences.
- **Isolated history.** A history failure never breaks a validation run.
- **Local only.** There are no credentials and no external network calls at runtime. Data stays on your machine.

## 10. Limitations and roadmap
- Reconciliation skips `concat` and `expression` fields.
- Numeric checks apply only to fields cast to a numeric type. A `direct` numeric column is treated as categorical.
- The SQL fragment check is a denylist, not a sandbox. Use trusted mappings only.
- Sources are CSV only, with types inferred by DuckDB.
- Runs are manual, with no scheduling.
- Planned: report export (CSV or JSON), direct database sources, scheduled runs.
