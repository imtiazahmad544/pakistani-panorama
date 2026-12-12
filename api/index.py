"""Vercel serverless entry point for the Pakistani Panorama FastAPI backend."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/panorama.db")
from app.main import app  # noqa: E402,F401
from app.db import init_db_and_seed  # noqa: E402
try:
    init_db_and_seed()
except Exception:
    pass  # lifespan will retry; health endpoint reports state honestly
