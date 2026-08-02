"""
tests/conftest.py
==================
Shared pytest fixtures. Uses a temporary SQLite database per test run so
tests never touch the developer's real data/app.db file.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def _isolated_database(monkeypatch):
    """Point the app at a fresh temp SQLite file for every test."""
    tmp_dir = tempfile.mkdtemp()
    db_path = os.path.join(tmp_dir, "test.db")
    monkeypatch.setenv("DATABASE_PATH", db_path)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key-not-real")

    from config import get_settings

    get_settings.cache_clear()

    from database import init_db

    init_db()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from main import app

    return TestClient(app)
