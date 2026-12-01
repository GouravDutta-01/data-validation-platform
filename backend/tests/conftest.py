from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import database

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.db")
    database.init_db()
    from app.main import app

    return TestClient(app)


@pytest.fixture()
def mapping_text() -> str:
    return (SAMPLES / "customer_mapping.json").read_text(encoding="utf-8")


@pytest.fixture()
def src_bytes() -> bytes:
    return (SAMPLES / "customers_src.csv").read_bytes()


@pytest.fixture()
def tgt_bytes() -> bytes:
    return (SAMPLES / "dim_customer.csv").read_bytes()


def files(src: bytes, tgt: bytes) -> dict:
    return {
        "source_file": ("customers_src.csv", src, "text/csv"),
        "target_file": ("dim_customer.csv", tgt, "text/csv"),
    }
