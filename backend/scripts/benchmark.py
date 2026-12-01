import csv
import sys
import tempfile
import time
from pathlib import Path

from app.engine.validator import run_validation_from_csv
from app.mapping.normalizer import normalize_mapping
from app.mapping.parser import parse_mapping_file
from app.recon.executor import run_reconciliation_from_csv

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
KEY = "customer_id"
KEY_STRIDE = 1000  # larger than any sample key (99), so scaled keys never collide


def scale_csv(src: Path, dst: Path, copies: int) -> int:
    with open(src, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        rows = list(reader)
    with open(dst, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        for i in range(copies):
            for r in rows:
                out = dict(r)
                out[KEY] = int(r[KEY]) + i * KEY_STRIDE
                w.writerow(out)
    return len(rows) * copies


def timed(label: str, fn) -> None:
    t0 = time.perf_counter()
    report = fn()
    print(f"  {label:<16} {time.perf_counter() - t0:8.2f}s  status={report.status}")


def main() -> None:
    copies = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    nm = normalize_mapping(parse_mapping_file(str(SAMPLES / "customer_mapping.json")))
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src.csv"
        tgt = Path(tmp) / "tgt.csv"
        n_src = scale_csv(SAMPLES / "customers_src.csv", src, copies)
        n_tgt = scale_csv(SAMPLES / "dim_customer.csv", tgt, copies)
        print(f"Benchmark: {n_src} source rows, {n_tgt} target rows")
        timed("transformation", lambda: run_validation_from_csv(nm, str(src), str(tgt)))
        timed("reconciliation", lambda: run_reconciliation_from_csv(nm, str(src), str(tgt)))


if __name__ == "__main__":
    main()
