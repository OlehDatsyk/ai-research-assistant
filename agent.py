"""
services/agent.py
==================
Agent construction and orchestration.

Two agents are provided:

1. `get_chat_agent_executor()` - a conversational, tool-calling agent
   (LangChain `AgentExecutor`) used by the /chat endpoint. It has access
   to the full toolbox and persistent memory via
   `RunnableWithMessageHistory`.

2. `build_research_graph()` - a LangGraph `StateGraph` implementing the
   explicit multi-step research workflow requested by the product spec:

       User Question -> Planning -> Tool Selection -> Tool Execution
                      -> Reasoning -> Final Answer

   Each stage is a distinct graph node so the workflow is inspectable,
   testable, and easy to extend (e.g. adding a "critique" or
   "human-in-the-loop" node later).

The OpenAI Responses API is used when `OPENAI_USE_RESPONSES_API=true`
(the default) via `langchain_openai.ChatOpenAI(use_responses_api=True)`,
which routes requests through OpenAI's newer `/v1/responses` endpoint
while keeping the familiar LangChain chat-model interface.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any, Dict, List, TypedDict

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph

from config import get_settings
from services.memory import get_session_history
from services.prompt_templates import (
    CHAT_AGENT_PROMPT,
    PLANNING_PROMPT,
    RESEARCH_AGENT_PROMPT,
)
from services.toolbox import get_all_tools

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# LLM factory
# ---------------------------------------------------------------------------

@lru_cache
def get_chat_model() -> ChatOpenAI:
    """Return a cached ChatOpenAI instance configured from settings.

    Using OpenAI's Responses API (`use_responses_api=True`) enables
    server-side conversation state, built-in tool primitives, and
    streaming of structured output events, while remaining a drop-in
    LangChain `ChatModel`.
    """
    settings = get_settings()
    base_kwargs = dict(
        api_key=settings.openai_api_key or "sk-placeholder",
        model=settings.openai_model,
        temperature=settings.openai_temperature,
        streaming=True,
    )
    if settings.openai_use_responses_api:
        try:
            # `use_responses_api` routes requests through OpenAI's newer
            # /v1/responses endpoint. Available in recent langchain-openai
            # releases; fall back gracefully on older versions so the app
            # still runs against the Chat Completions API.
            return ChatOpenAI(use_responses_api=True, **base_kwargs)
        except TypeError:
            logger.warning(
                "Installed langchain-openai version does not support "
                "use_responses_api; falling back to the Chat Completions API. "
                "Upgrade langchain-openai to use the Responses API."
            )
    return ChatOpenAI(**base_kwargs)


# ---------------------------------------------------------------------------
# Conversational tool-calling agent (used by /chat)
# ---------------------------------------------------------------------------

@lru_cache
def _build_chat_agent_executor() -> AgentExecutor:
    settings = get_settings()
    llm = get_chat_model()
    tools = get_all_tools()
    agent = create_tool_calling_agent(llm=llm, tools=tools, prompt=CHAT_AGENT_PROMPT)
    return AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=settings.agent_verbose,
        max_iterations=settings.agent_max_iterations,
        handle_parsing_errors=True,
        return_intermediate_steps=True,
    )


def get_chat_agent_with_memory() -> RunnableWithMessageHistory:
    """Chat agent wrapped with persistent, per-conversation memory."""
    executor = _build_chat_agent_executor()
    return RunnableWithMessageHistory(
        executor,
        get_session_history,
        input_messages_key="input",
        history_messages_key="chat_history",
    )


# ---------------------------------------------------------------------------
# LangGraph Research Workflow
# ---------------------------------------------------------------------------

class ResearchState(TypedDict, total=False):
    """Shared state threaded through the research LangGraph."""

    topic: str
    depth: str
    plan: List[str]
    notes: List[Dict[str, Any]]  # [{"sub_question": str, "answer": str}]
    final_answer: str
    sources: List[Dict[str, str]]


DEPTH_TO_SUBQUESTIONS = {"quick": 2, "standard": 4, "deep": 6}


def _planning_node(state: ResearchState) -> ResearchState:
    """Stage 1: Planning - break the topic into researchable sub-questions."""
    llm = get_chat_model()
    chain = PLANNING_PROMPT | llm
    result = chain.invoke({"topic": state["topic"], "depth": state.get("depth", "standard")})
    text = result.content if hasattr(result, "content") else str(result)

    max_items = DEPTH_TO_SUBQUESTIONS.get(state.get("depth", "standard"), 4)
    sub_questions: List[str] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        # Strip leading numbering like "1.", "1)", "-"
        cleaned = line.lstrip("0123456789.-) ").strip()
        if cleaned:
            sub_questions.append(cleaned)

    if not sub_questions:
        sub_questions = [state["topic"]]

    state["plan"] = sub_questions[:max_items]
    logger.info("Research plan for %r: %s", state["topic"], state["plan"])
    return state


def _tool_selection_and_execution_node(state: ResearchState) -> ResearchState:
    """Stage 2 + 3: Tool Selection & Tool Execution.

    For each sub-question in the plan, run a tool-calling agent that
    decides which tools to call (web search, wikipedia, calculator, pdf,
    summarizer, translator) and executes them to gather grounded notes.
    """
    settings = get_settings()
    llm = get_chat_model()
    tools = get_all_tools()
    agent = create_tool_calling_agent(llm=llm, tools=tools, prompt=RESEARCH_AGENT_PROMPT)
    executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=settings.agent_verbose,
        max_iterations=settings.agent_max_iterations,
        handle_parsing_errors=True,
    )

    notes: List[Dict[str, Any]] = []
    for sub_question in state["plan"]:
        try:
            result = executor.invoke(
                {"topic": state["topic"], "sub_question": sub_question}
            )
            answer = result.get("output", "")
        except Exception as exc:  # pragma: no cover - network dependent
            logger.exception("Tool execution failed for sub-question %r", sub_question)
            answer = f"(Research step failed: {exc})"
        notes.append({"sub_question": sub_question, "answer": answer})

    state["notes"] = notes
    return state


def _reasoning_node(state: ResearchState) -> ResearchState:
    """Stage 4: Reasoning - synthesize notes into a coherent draft answer.

    The final structured report is produced separately by
    `services/report_generator.py`; this node produces the free-form
    synthesis text that feeds that step, keeping the LangGraph focused on
    orchestration rather than output formatting.
    """
    llm = get_chat_model()
    notes_text = "\n\n".join(
        f"Sub-question: {n['sub_question']}\nFindings: {n['answer']}" for n in state["notes"]
    )
    messages: List[BaseMessage] = [
        SystemMessage(
            content=(
                "You are a research analyst. Synthesize the following research "
                "notes into a coherent, de-duplicated narrative answering the "
                "overall topic. Note any disagreements or gaps in the research."
            )
        ),
        HumanMessage(content=f"Topic: {state['topic']}\n\nNotes:\n{notes_text}"),
    ]
    result = llm.invoke(messages)
    state["final_answer"] = result.content if hasattr(result, "content") else str(result)
    return state


def _finalize_node(state: ResearchState) -> ResearchState:
    """Stage 5: Final Answer - light bookkeeping before returning state."""
    # Sources are extracted later by the report generator from the raw
    # notes text (URLs mentioned by tools). We keep a placeholder here so
    # downstream consumers always find the key present.
    state.setdefault("sources", [])
    return state


@lru_cache
def build_research_graph():
    """Compile and cache the LangGraph research workflow.

    Graph shape:

        planning -> tool_selection_and_execution -> reasoning -> finalize -> END
    """
    graph = StateGraph(ResearchState)
    graph.add_node("planning", _planning_node)
    graph.add_node("tool_selection_and_execution", _tool_selection_and_execution_node)
    graph.add_node("reasoning", _reasoning_node)
    graph.add_node("finalize", _finalize_node)

    graph.set_entry_point("planning")
    graph.add_edge("planning", "tool_selection_and_execution")
    graph.add_edge("tool_selection_and_execution", "reasoning")
    graph.add_edge("reasoning", "finalize")
    graph.add_edge("finalize", END)

    return graph.compile()


def run_research_workflow(topic: str, depth: str = "standard") -> ResearchState:
    """Synchronously execute the research LangGraph end-to-end."""
    app = build_research_graph()
    initial_state: ResearchState = {"topic": topic, "depth": depth}
    final_state = app.invoke(initial_state)
    return final_state
