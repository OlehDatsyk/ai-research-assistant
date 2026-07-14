"""tests/test_memory.py - tests for conversation memory persistence."""

from __future__ import annotations

from services.memory import MemoryService


def test_create_and_fetch_conversation():
    conv = MemoryService.create_conversation("Test Conversation")
    fetched = MemoryService.get_conversation(conv.id)
    assert fetched is not None
    assert fetched.title == "Test Conversation"


def test_add_and_list_messages():
    conv = MemoryService.create_conversation()
    MemoryService.add_message(conv.id, "user", "Hello there")
    MemoryService.add_message(conv.id, "assistant", "Hi! How can I help?")

    messages = MemoryService.get_messages(conv.id)
    assert len(messages) == 2
    assert messages[0].role == "user"
    assert messages[1].role == "assistant"
    assert MemoryService.message_count(conv.id) == 2


def test_search_messages_returns_snippet():
    conv = MemoryService.create_conversation("Search Target")
    MemoryService.add_message(conv.id, "user", "What is quantum entanglement?")

    results = MemoryService.search_messages("quantum")
    assert len(results) == 1
    assert "quantum" in results[0]["snippet"].lower()


def test_delete_conversation_removes_messages():
    conv = MemoryService.create_conversation()
    MemoryService.add_message(conv.id, "user", "temp message")
    MemoryService.delete_conversation(conv.id)

    assert MemoryService.get_conversation(conv.id) is None
    assert MemoryService.get_messages(conv.id) == []
