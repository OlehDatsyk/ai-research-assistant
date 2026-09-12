"""
routers/memory.py
==================
Conversation history management: list conversations, fetch full
transcript, rename/delete, and full-text search across all stored
conversations (services/memory.py backs all of this with SQLite).
"""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from schemas import (
    ChatMessageSchema,
    ConversationDetailSchema,
    ConversationSchema,
    ConversationSearchResult,
)
from services.memory import MemoryService

router = APIRouter(prefix="/api/memory", tags=["Memory"])


class RenameConversationRequest(BaseModel):
    title: str


@router.get(
    "/conversations",
    response_model=List[ConversationSchema],
    summary="List all conversations",
)
def list_conversations() -> List[ConversationSchema]:
    conversations = MemoryService.list_conversations()
    return [
        ConversationSchema(
            id=c.id,
            title=c.title,
            created_at=c.created_at,
            updated_at=c.updated_at,
            message_count=MemoryService.message_count(c.id),
        )
        for c in conversations
    ]


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailSchema,
    summary="Get full conversation transcript",
)
def get_conversation(conversation_id: str) -> ConversationDetailSchema:
    conv = MemoryService.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages = MemoryService.get_messages(conversation_id)
    return ConversationDetailSchema(
        id=conv.id,
        title=conv.title,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
        message_count=len(messages),
        messages=[
            ChatMessageSchema(role=m.role, content=m.content, created_at=m.created_at)
            for m in messages
        ],
    )


@router.patch(
    "/conversations/{conversation_id}",
    response_model=ConversationSchema,
    summary="Rename a conversation",
)
def rename_conversation(
    conversation_id: str, payload: RenameConversationRequest
) -> ConversationSchema:
    conv = MemoryService.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    MemoryService.rename_conversation(conversation_id, payload.title)
    updated = MemoryService.get_conversation(conversation_id)
    return ConversationSchema(
        id=updated.id,
        title=updated.title,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
        message_count=MemoryService.message_count(updated.id),
    )


@router.delete(
    "/conversations/{conversation_id}",
    status_code=204,
    response_model=None,
    summary="Delete a conversation and its messages",
)
def delete_conversation(conversation_id: str) -> None:
    conv = MemoryService.get_conversation(conversation_id)
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    MemoryService.delete_conversation(conversation_id)


@router.get(
    "/search",
    response_model=List[ConversationSearchResult],
    summary="Full-text search across all conversation history",
)
def search_history(q: str = Query(..., min_length=1)) -> List[ConversationSearchResult]:
    results = MemoryService.search_messages(q)
    return [ConversationSearchResult(**r) for r in results]
