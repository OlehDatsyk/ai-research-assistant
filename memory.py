"""
services/memory.py
===================
Conversation memory service.

Implements a custom `BaseChatMessageHistory` backed by SQLite so that
LangChain's memory abstractions (and our own chat/search endpoints) share
a single source of truth for conversation state. This gives us:

  * Persistent memory across process restarts (unlike in-memory buffers)
  * Full-text search across historical conversations
  * A simple data model reusable outside of LangChain (routers/memory.py)
"""

from __future__ import annotations

import logging
from typing import List, Optional

from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from database import get_connection
from models import Conversation, Message, new_id, utcnow_iso

logger = logging.getLogger(__name__)


class SQLiteChatMessageHistory(BaseChatMessageHistory):
    """LangChain-compatible chat history persisted in SQLite."""

    def __init__(self, conversation_id: str):
        self.conversation_id = conversation_id
        MemoryService.ensure_conversation(conversation_id)

    @property
    def messages(self) -> List[BaseMessage]:  # type: ignore[override]
        rows = MemoryService.get_messages(self.conversation_id)
        converted: List[BaseMessage] = []
        for row in rows:
            if row.role == "user":
                converted.append(HumanMessage(content=row.content))
            elif row.role == "assistant":
                converted.append(AIMessage(content=row.content))
            elif row.role == "system":
                converted.append(SystemMessage(content=row.content))
        return converted

    def add_message(self, message: BaseMessage) -> None:  # type: ignore[override]
        role_map = {"human": "user", "ai": "assistant", "system": "system"}
        role = role_map.get(message.type, "user")
        MemoryService.add_message(self.conversation_id, role, str(message.content))

    def clear(self) -> None:
        MemoryService.delete_conversation(self.conversation_id)
        MemoryService.ensure_conversation(self.conversation_id)


class MemoryService:
    """Static helpers for conversation & message persistence."""

    # ------------------------------------------------------------------
    # Conversations
    # ------------------------------------------------------------------

    @staticmethod
    def ensure_conversation(conversation_id: str, title: Optional[str] = None) -> Conversation:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
            if row:
                return Conversation.from_row(row)

            conv = Conversation(id=conversation_id, title=title or "New Conversation")
            conn.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) "
                "VALUES (?, ?, ?, ?)",
                (conv.id, conv.title, conv.created_at, conv.updated_at),
            )
            conn.commit()
            return conv

    @staticmethod
    def create_conversation(title: str = "New Conversation") -> Conversation:
        conv = Conversation(title=title)
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO conversations (id, title, created_at, updated_at) "
                "VALUES (?, ?, ?, ?)",
                (conv.id, conv.title, conv.created_at, conv.updated_at),
            )
            conn.commit()
        return conv

    @staticmethod
    def list_conversations(limit: int = 50) -> List[Conversation]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM conversations ORDER BY updated_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [Conversation.from_row(r) for r in rows]

    @staticmethod
    def get_conversation(conversation_id: str) -> Optional[Conversation]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
        return Conversation.from_row(row) if row else None

    @staticmethod
    def rename_conversation(conversation_id: str, title: str) -> None:
        with get_connection() as conn:
            conn.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ?",
                (title, utcnow_iso(), conversation_id),
            )
            conn.commit()

    @staticmethod
    def delete_conversation(conversation_id: str) -> None:
        with get_connection() as conn:
            conn.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            conn.commit()

    @staticmethod
    def message_count(conversation_id: str) -> int:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM messages WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
        return int(row["c"]) if row else 0

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    @staticmethod
    def add_message(conversation_id: str, role: str, content: str) -> Message:
        msg = Message(conversation_id=conversation_id, role=role, content=content)
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO messages (id, conversation_id, role, content, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (msg.id, msg.conversation_id, msg.role, msg.content, msg.created_at),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (utcnow_iso(), conversation_id),
            )
            conn.commit()
        return msg

    @staticmethod
    def get_messages(conversation_id: str, limit: int = 200) -> List[Message]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM messages WHERE conversation_id = ? "
                "ORDER BY created_at ASC LIMIT ?",
                (conversation_id, limit),
            ).fetchall()
        return [Message.from_row(r) for r in rows]

    @staticmethod
    def search_messages(query: str, limit: int = 25) -> List[dict]:
        """Simple LIKE-based full text search across all conversations."""
        like_query = f"%{query}%"
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT m.conversation_id, m.role, m.content, m.created_at, c.title
                FROM messages m
                JOIN conversations c ON c.id = m.conversation_id
                WHERE m.content LIKE ?
                ORDER BY m.created_at DESC
                LIMIT ?
                """,
                (like_query, limit),
            ).fetchall()

        results = []
        for row in rows:
            content = row["content"]
            idx = content.lower().find(query.lower())
            start = max(0, idx - 40)
            end = min(len(content), idx + len(query) + 40)
            snippet = ("..." if start > 0 else "") + content[start:end] + (
                "..." if end < len(content) else ""
            )
            results.append(
                {
                    "conversation_id": row["conversation_id"],
                    "title": row["title"],
                    "snippet": snippet,
                    "matched_role": row["role"],
                    "created_at": row["created_at"],
                }
            )
        return results


def get_session_history(conversation_id: str) -> BaseChatMessageHistory:
    """Factory used by `RunnableWithMessageHistory` (see services/agent.py)."""
    return SQLiteChatMessageHistory(conversation_id)
