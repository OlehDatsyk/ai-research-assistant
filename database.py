"""
database.py
============
Lightweight SQLite data layer.

We intentionally avoid a heavy ORM (SQLAlchemy) to keep the persistence
layer transparent and easy to reason about for a reference project. All
access goes through the `get_connection()` context manager which:

  * enables WAL mode for better concurrent read/write behaviour
  * enables foreign key constraints
  * returns rows as `sqlite3.Row` (dict-like access)

`init_db()` is called once on application startup (see main.py) and is
idempotent (safe to call multiple times).
"""

from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from config import get_settings

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT 'New Conversation',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system', 'tool')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (conversation_id) REFERENCES conversations (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation_id ON messages (conversation_id);

CREATE TABLE IF NOT EXISTS research_requests (
    id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'running', 'completed', 'failed')
    ),
    depth TEXT NOT NULL DEFAULT 'standard',
    conversation_id TEXT,
    error_message TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (conversation_id) REFERENCES conversations (id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    research_request_id TEXT NOT NULL,
    topic TEXT NOT NULL,
    executive_summary TEXT NOT NULL,
    key_findings TEXT NOT NULL,       -- JSON encoded list[str]
    detailed_analysis TEXT NOT NULL,
    pros TEXT NOT NULL,               -- JSON encoded list[str]
    cons TEXT NOT NULL,               -- JSON encoded list[str]
    recommendations TEXT NOT NULL,    -- JSON encoded list[str]
    sources TEXT NOT NULL,            -- JSON encoded list[dict]
    markdown TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (research_request_id) REFERENCES research_requests (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_reports_request_id ON reports (research_request_id);
"""


def init_db() -> None:
    """Create the SQLite database file (if needed) and apply the schema."""
    settings = get_settings()
    Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)

    with get_connection() as conn:
        conn.executescript(SCHEMA)
        conn.commit()
    logger.info("Database initialized at %s", settings.database_path)


@contextmanager
def get_connection() -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection configured with sane defaults.

    Usage:
        with get_connection() as conn:
            conn.execute(...)
            conn.commit()
    """
    settings = get_settings()
    conn = sqlite3.connect(settings.database_path, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
