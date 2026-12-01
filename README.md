# ETL Testing Platform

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
| API | `backend/app/api` (routers in `main.py`) | HTTP endpoints, request validation, error mapping |
| Mapping | `backend/app/mapping` | Pydantic schema, parser and normalizer (shared by both engines) |
| SQL generation | `backend/app/sqlgen` | Deterministic expression and query generation |
| Transformation engine | `backend/app/engine` | Loads CSVs into DuckDB, runs the expected SQL, compares results |
| Reconciliation engine | `backend/app/recon` | Builds and runs the check queries, evaluates pass or fail |
| Persistence | `backend/app/db` | SQLite run history (`backend/data/dq_platform.db`, git-ignored) |
| Frontend | `frontend/src` | Transformation, Reconciliation and History pages |
| Demo | `backend/demo/index.html` | Zero-Node UI served at `/demo/` |

---

## 3. Core logic

### 3.1 Mapping file
A mapping declares the source table, the target table, the key column(s), an optional source filter, and a list of target fields. Each field has `source_columns` and a `transformation`.

Supported transformation types in the sample mapping:

| Type | Example result |
|---|---|
| direct | `"s"."customer_id"` |
| concat | `CONCAT_WS(' ', "s"."first_name", "s"."last_name")` |
| lower / upper / trim | `LOWER("s"."email")`, `UPPER("s"."country")`, `TRIM("s"."city")` |
| coalesce | `COALESCE("s"."status", 'UNKNOWN')` |
| cast | `CAST("s"."balance_str" AS DECIMAL(18,2))` |
| expression | `(credit_limit * 2)` |
| constant | `'CRM'` |

The parser validates the mapping with Pydantic. A bad mapping returns `valid: false` with a list of errors, and the engines are never run.

### 3.2 Expected SQL (deterministic)
Each field's transformation becomes a SQL expression. The expressions are assembled into one `SELECT` over the source table, with the mapping's filter applied (for example `WHERE (is_deleted = 0)`). The same mapping always produces the same SQL, and a test enforces this.

### 3.3 Transformation validation
1. Load the source and target CSVs into DuckDB as `customers_src` and `dim_customer`.
2. Run the generated expected SQL against the source.
3. Join the expected rows to the target rows on the key.
4. Compare each field using null-safe equality (`IS NOT DISTINCT FROM`).
5. Report missing rows, extra rows and per-field mismatches, then give an overall PASS or FAIL.

If the files are swapped or the schema doesn't match, DuckDB raises an error. The API returns it as an execution error, not a crash.

### 3.4 Reconciliation checks
The source logic is wrapped in a CTE named `recon_src`. Every check compares `recon_src` with the target table.

| Check | What it computes |
|---|---|
| `row_count` | `source_count` and `target_count` |
| `key_reconciliation` | `missing_in_target`, `extra_in_target`, `duplicate_keys_source`, `duplicate_keys_target` (anti-joins and `GROUP BY ... HAVING COUNT(*) > 1`) |
| `numeric_<col>` | non-null count, sum, min, max and avg on both sides |
| `categorical_<col>` | distinct count and null count on both sides |
| `distribution_<col>` | value frequencies on both sides, joined with a `FULL OUTER JOIN` so values present on only one side still show up |

Checks are generated per column, so the sample mapping produces 13 queries. The `concat` and `expression` fields are currently skipped.

### 3.5 Run history
Each run stores its type, timestamp, status and full report JSON in SQLite. The History page and the `/api/history` endpoints list, view and delete runs.

---

## 4. API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Liveness check |
| POST | `/api/transformation/generate-sql` | Mapping JSON in, expected SQL and field list out |
| POST | `/api/transformation/validate` | Multipart: `mapping_json`, `source_file`, `target_file` |
| POST | `/api/reconciliation/generate-sql` | Mapping JSON in, check queries out |
| POST | `/api/reconciliation/run` | Multipart: `mapping_json`, `source_file`, `target_file` |
| GET | `/api/history/runs` | List runs (optional `run_type` filter) |
| GET | `/api/history/runs/{id}` | Run detail |
| DELETE | `/api/history/runs/{id}` | Delete a run |

Interactive docs: http://127.0.0.1:8000/docs

---

## 5. Setup

### Backend (Windows PowerShell)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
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
- 10 integration tests cover health, SQL generation, determinism, bad mappings, defect detection, swapped files and the history lifecycle.
- The benchmark replicates the samples, so 20000 gives about 100,000 rows per side. Reference run on a laptop: transformation about 0.44s and reconciliation about 0.38s. The benchmark measures speed only, so `status=FAIL` there is expected, because the defects are replicated.

---

## 8. Project layout
```
backend/
  app/
    mapping/   schema, parser, normalizer
    sqlgen/    expression and query generation
    engine/    transformation execution
    recon/     reconciliation SQL and execution
    db/        SQLite history
    main.py    FastAPI app, routers, /demo mount
  demo/        index.html
  samples/     mapping and CSVs with deliberate defects
  scripts/     benchmark
  tests/       integration tests
frontend/      React, TypeScript, Vite, MUI
```

---

## 9. Design decisions
- **One mapping, two engines.** There is no duplicated parsing logic, and the engines can't disagree about the mapping.
- **Deterministic SQL.** Results are reproducible, auditable and unit-testable.
- **DuckDB.** It is in-process, reads CSVs directly and is fast on analytic queries, so there is no server to run.
- **Null-safe comparisons.** `IS NOT DISTINCT FROM` stops NULLs from hiding mismatches.
- **Local only.** There are no credentials and no external network calls. Data stays on your machine.

## 10. Limitations and roadmap
- Reconciliation skips `concat` and `expression` fields.
- Sources are CSV only.
- Runs are manual, with no scheduling.
- Planned: report export (CSV or JSON), direct database sources, scheduled runs.

