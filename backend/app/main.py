from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path
from fastapi.staticfiles import StaticFiles

from app.api import health, history, mapping, reconciliation, transformation
from app.core.config import APP_NAME, APP_VERSION, CORS_ORIGINS
from app.db.database import init_db

init_db()

app = FastAPI(title=APP_NAME, version=APP_VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api")
app.include_router(mapping.router, prefix="/api")
app.include_router(transformation.router, prefix="/api")
app.include_router(reconciliation.router, prefix="/api")
app.include_router(history.router, prefix="/api")

app.mount("/demo", StaticFiles(directory=Path(__file__).resolve().parents[1] / "demo", html=True), name="demo")

