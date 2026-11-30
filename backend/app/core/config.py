from pathlib import Path

# backend/ directory (parent of app/)
BASE_DIR = Path(__file__).resolve().parents[2]

# Local data directory (git-ignored). Holds the SQLite metadata DB.
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

SQLITE_PATH = DATA_DIR / "metadata.db"

APP_NAME = "Enterprise Data Quality and Reconciliation Platform"
APP_VERSION = "0.1.0"

# Origins allowed to call the API directly (the Vite proxy normally avoids CORS).
CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
