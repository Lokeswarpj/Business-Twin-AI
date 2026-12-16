"""Pytest fixtures providing an isolated SQLite DB, encryption key, and FastAPI TestClient."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

_TEST_DIR = Path(tempfile.mkdtemp(prefix="bt_ai_test_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TEST_DIR / 'test_business_twin.db').as_posix()}"
os.environ["ENCRYPTION_KEY_PATH"] = str(_TEST_DIR / "test_demo.key")
os.environ["APP_ENV"] = "development"
os.environ["APP_HOST"] = "127.0.0.1"

from app.config import get_settings  # noqa: E402
from app.data.seed import seed_database  # noqa: E402
from app.main import app  # noqa: E402
from app.services.auth import reset_rate_limiter  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def seeded_test_db():
    get_settings.cache_clear()
    stats = seed_database(reset=True)
    assert stats["merchants"] == 60
    return stats


@pytest.fixture()
def client() -> TestClient:
    reset_rate_limiter()
    with TestClient(app, base_url="http://127.0.0.1:8000") as c:
        yield c
