import json

from tests.conftest import files


def test_health(client):
    assert client.get("/api/health").status_code == 200


def test_transformation_generate_sql(client, mapping_text):
    r = client.post("/api/transformation/generate-sql", json=json.loads(mapping_text))
    body = r.json()
    assert body["valid"] is True
    assert "SELECT" in body["expected_sql"]
    assert len(body["fields"]) == 9


def test_transformation_sql_is_deterministic(client, mapping_text):
    m = json.loads(mapping_text)
    a = client.post("/api/transformation/generate-sql", json=m).json()["expected_sql"]
    b = client.post("/api/transformation/generate-sql", json=m).json()["expected_sql"]
    assert a == b


def test_transformation_bad_mapping_is_rejected(client, mapping_text):
    m = json.loads(mapping_text)
    for f in m["fields"]:
        t = f.get("transformation", {})
        if str(t.get("type", "")).lower() == "expression":
            t["expression"] = "credit_limit; DROP TABLE x"
            break
    body = client.post("/api/transformation/generate-sql", json=m).json()
    assert body["valid"] is False
    assert any("';'" in e["message"] for e in body["errors"])


def test_transformation_validate_defective_data(client, mapping_text, src_bytes, tgt_bytes):
    r = client.post(
        "/api/transformation/validate",
        data={"mapping_json": mapping_text},
        files=files(src_bytes, tgt_bytes),
    )
    body = r.json()
    assert body["valid"] is True
    rep = body["report"]
    assert rep["status"] == "FAIL"
    assert (rep["source_rows"], rep["expected_rows"], rep["target_rows"]) == (5, 4, 5)
    assert rep["missing_in_target"] == 0
    assert rep["extra_in_target"] == 1
    failed = {f["target_column"] for f in rep["fields"] if f["status"] == "FAIL"}
    assert failed == {"email", "balance"}
    assert body["run_id"] is not None


def test_transformation_swapped_files_give_execution_error(client, mapping_text, src_bytes, tgt_bytes):
    r = client.post(
        "/api/transformation/validate",
        data={"mapping_json": mapping_text},
        files=files(tgt_bytes, src_bytes),
    )
    body = r.json()
    assert body["valid"] is False
    assert body["errors"][0]["location"] == "execution"


def test_reconciliation_generate_sql(client, mapping_text):
    body = client.post("/api/reconciliation/generate-sql", json=json.loads(mapping_text)).json()
    assert body["valid"] is True
    assert len(body["queries"]) == 13


def test_reconciliation_run_defective_data(client, mapping_text, src_bytes, tgt_bytes):
    r = client.post(
        "/api/reconciliation/run",
        data={"mapping_json": mapping_text},
        files=files(src_bytes, tgt_bytes),
    )
    body = r.json()
    assert body["valid"] is True
    rep = body["report"]
    assert rep["status"] == "FAIL"
    assert rep["total_checks"] == 13
    assert rep["passed_checks"] == 3
    assert rep["failed_checks"] == 10
    assert body["run_id"] is not None


def test_reconciliation_swapped_files_give_execution_error(client, mapping_text, src_bytes, tgt_bytes):
    r = client.post(
        "/api/reconciliation/run",
        data={"mapping_json": mapping_text},
        files=files(tgt_bytes, src_bytes),
    )
    body = r.json()
    assert body["valid"] is False
    assert body["errors"][0]["location"] == "execution"


def test_history_lifecycle(client, mapping_text, src_bytes, tgt_bytes):
    assert client.get("/api/history/runs").json() == []

    client.post("/api/transformation/validate", data={"mapping_json": mapping_text},
                files=files(src_bytes, tgt_bytes))
    client.post("/api/reconciliation/run", data={"mapping_json": mapping_text},
                files=files(src_bytes, tgt_bytes))
    # a failed execution must not be stored
    client.post("/api/reconciliation/run", data={"mapping_json": mapping_text},
                files=files(tgt_bytes, src_bytes))

    runs = client.get("/api/history/runs").json()
    assert [r["run_type"] for r in runs] == ["RECONCILIATION", "TRANSFORMATION"]

    only_t = client.get("/api/history/runs", params={"run_type": "TRANSFORMATION"}).json()
    assert len(only_t) == 1

    detail = client.get(f"/api/history/runs/{runs[0]['id']}").json()
    assert detail["report"]["total_checks"] == 13

    assert client.delete(f"/api/history/runs/{runs[0]['id']}").status_code == 200
    assert client.get(f"/api/history/runs/{runs[0]['id']}").status_code == 404
    assert client.get("/api/history/runs", params={"run_type": "BOGUS"}).status_code == 400
