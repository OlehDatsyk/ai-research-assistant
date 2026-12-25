"""
models.py
=========
Internal domain models that map 1:1 to database rows.

These are intentionally kept separate from `schemas.py` (the Pydantic
models used at the API boundary) following clean-architecture practice:
persistence-shape and API-shape are allowed to evolve independently.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def new_id() -> str:
    return str(uuid.uuid4())


def utcnow_iso() -> str:
    # Naive UTC ISO string, as before (datetime.utcnow() is deprecated).
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat()


@dataclass
class Conversation:
    id: str = field(default_factory=new_id)
    title: str = "New Conversation"
    created_at: str = field(default_factory=utcnow_iso)
    updated_at: str = field(default_factory=utcnow_iso)

    @staticmethod
    def from_row(row: sqlite3.Row) -> "Conversation":
        return Conversation(
            id=row["id"],
            title=row["title"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


@dataclass
class Message:
    id: str = field(default_factory=new_id)
    conversation_id: str = ""
    role: str = "user"  # user | assistant | system | tool
    content: str = ""
    created_at: str = field(default_factory=utcnow_iso)

    @staticmethod
    def from_row(row: sqlite3.Row) -> "Message":
        return Message(
            id=row["id"],
            conversation_id=row["conversation_id"],
            role=row["role"],
            content=row["content"],
            created_at=row["created_at"],
        )


@dataclass
class ResearchRequest:
    id: str = field(default_factory=new_id)
    topic: str = ""
    status: str = "pending"  # pending | running | completed | failed
    depth: str = "standard"  # quick | standard | deep
    conversation_id: Optional[str] = None
    error_message: Optional[str] = None
    created_at: str = field(default_factory=utcnow_iso)
    updated_at: str = field(default_factory=utcnow_iso)

    @staticmethod
    def from_row(row: sqlite3.Row) -> "ResearchRequest":
        return ResearchRequest(
            id=row["id"],
            topic=row["topic"],
            status=row["status"],
            depth=row["depth"],
            conversation_id=row["conversation_id"],
            error_message=row["error_message"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )


@dataclass
class Report:
    id: str = field(default_factory=new_id)
    research_request_id: str = ""
    topic: str = ""
    executive_summary: str = ""
    key_findings: List[str] = field(default_factory=list)
    detailed_analysis: str = ""
    pros: List[str] = field(default_factory=list)
    cons: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    sources: List[Dict[str, Any]] = field(default_factory=list)
    markdown: str = ""
    created_at: str = field(default_factory=utcnow_iso)

    @staticmethod
    def from_row(row: sqlite3.Row) -> "Report":
        return Report(
            id=row["id"],
            research_request_id=row["research_request_id"],
            topic=row["topic"],
            executive_summary=row["executive_summary"],
            key_findings=json.loads(row["key_findings"]),
            detailed_analysis=row["detailed_analysis"],
            pros=json.loads(row["pros"]),
            cons=json.loads(row["cons"]),
            recommendations=json.loads(row["recommendations"]),
            sources=json.loads(row["sources"]),
            markdown=row["markdown"],
            created_at=row["created_at"],
        )
