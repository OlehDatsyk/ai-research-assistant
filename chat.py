"""
routers/chat.py
================
Conversational chat endpoint backed by the tool-calling agent and
persistent SQLite-backed memory (services/agent.py, services/memory.py).

Two modes are exposed:

  * POST /api/chat            - synchronous JSON response
  * POST /api/chat/stream     - Server-Sent Events (SSE) streaming response

Streaming demonstrates LangChain's `.astream()` / `.stream()` support for
incremental token delivery, which the frontend (static/js/app.js)
consumes to render the assistant's reply as it is generated.
"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from schemas import ChatMessageSchema, ChatRequest, ChatResponse
from services.agent import get_chat_agent_with_memory
from services.memory import MemoryService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["Chat"])


def _ensure_conversation(conversation_id: str | None) -> str:
    if conversation_id:
        MemoryService.ensure_conversation(conversation_id)
        return conversation_id
    conv = MemoryService.create_conversation()
    return conv.id


@router.post("", response_model=ChatResponse, summary="Send a chat message (non-streaming)")
def chat(request: ChatRequest) -> ChatResponse:
    conversation_id = _ensure_conversation(request.conversation_id)
    agent = get_chat_agent_with_memory()

    try:
        result = agent.invoke(
            {"input": request.message},
            config={"configurable": {"session_id": conversation_id}},
        )
    except Exception as exc:
        logger.exception("Chat agent invocation failed")
        raise HTTPException(status_code=502, detail=f"Agent execution failed: {exc}") from exc

    output_text = result.get("output", "") if isinstance(result, dict) else str(result)
    tool_calls = []
    if isinstance(result, dict):
        for step in result.get("intermediate_steps", []):
            try:
                action = step[0]
                tool_calls.append(getattr(action, "tool", "unknown_tool"))
            except Exception:  # pragma: no cover - defensive
                continue

    return ChatResponse(
        conversation_id=conversation_id,
        message=ChatMessageSchema(role="assistant", content=output_text),
        tool_calls=tool_calls,
    )


@router.post("/stream", summary="Send a chat message (SSE streaming)")
async def chat_stream(request: ChatRequest) -> StreamingResponse:
    conversation_id = _ensure_conversation(request.conversation_id)
    agent = get_chat_agent_with_memory()

    async def event_generator():
        yield f"event: start\ndata: {json.dumps({'conversation_id': conversation_id})}\n\n"
        try:
            async for chunk in agent.astream(
                {"input": request.message},
                config={"configurable": {"session_id": conversation_id}},
            ):
                # AgentExecutor streaming yields dicts with keys such as
                # 'actions', 'steps', or 'output' depending on the stage.
                if "actions" in chunk:
                    for action in chunk["actions"]:
                        tool_name = getattr(action, "tool", "unknown_tool")
                        payload = json.dumps({"tool": tool_name})
                        yield f"event: tool_call\ndata: {payload}\n\n"
                if "output" in chunk and chunk["output"]:
                    payload = json.dumps({"content": chunk["output"]})
                    yield f"event: token\ndata: {payload}\n\n"
            yield "event: done\ndata: {}\n\n"
        except Exception as exc:  # pragma: no cover - network/LLM dependent
            logger.exception("Streaming chat failed")
            payload = json.dumps({"error": str(exc)})
            yield f"event: error\ndata: {payload}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
