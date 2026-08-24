# Architecture

This document explains how the AI Research Assistant is put together: the
concepts it relies on (chains, memory, tools, agents, structured output,
streaming, the Responses API) and how they map to files in this repo.

---

## 1. High-level overview

```
                         ┌────────────────────┐
                         │      Browser        │
                         │  (templates + JS)    │
                         └─────────┬───────────┘
                                   │ HTTP / SSE
                         ┌─────────▼───────────┐
                         │      FastAPI          │
                         │   (routers/*.py)       │
                         └─────────┬───────────┘
                                   │
                 ┌─────────────────┼──────────────────┐
                 │                 │                  │
        ┌────────▼───────┐ ┌───────▼────────┐ ┌───────▼────────┐
        │ services/agent  │ │ services/memory │ │services/report_ │
        │  (LangChain +   │ │  (SQLite chat   │ │  generator       │
        │   LangGraph)    │ │   history)      │ │ (structured out) │
        └────────┬───────┘ └───────┬────────┘ └───────┬────────┘
                 │                 │                  │
                 └─────────────────┼──────────────────┘
                                   │
                         ┌─────────▼───────────┐
                         │      database.py       │
                         │   (SQLite, sqlite3)     │
                         └────────────────────────┘
```

`main.py` wires FastAPI routers to services; routers stay thin (HTTP
concerns only) and delegate all business logic to `services/`.

---

## 2. Chains

A **chain** in LangChain is a composed sequence of steps - typically a
prompt template piped into a chat model, optionally piped into an output
parser. This repo uses the LangChain Expression Language (LCEL) `|`
operator throughout, e.g. in `services/report_generator.py`:

```python
chain = REPORT_PROMPT | structured_llm
report = chain.invoke({"topic": topic, "research_notes": research_notes_text})
```

Here `REPORT_PROMPT` (a `ChatPromptTemplate`) is piped into
`structured_llm` (a chat model wrapped with `.with_structured_output(...)`).
Invoking the chain runs both steps as one unit. Chains are used for:

* Planning (`services/agent.py::_planning_node`)
* Summarization / translation tools (`services/toolbox.py`)
* Report generation (`services/report_generator.py`)

---

## 3. Memory

Memory is how the assistant "remembers" earlier turns of a conversation.
`services/memory.py` implements a custom `BaseChatMessageHistory` -
`SQLiteChatMessageHistory` - backed by the `conversations` and `messages`
SQLite tables (see `database.py`). This is wired into the chat agent via
LangChain's `RunnableWithMessageHistory`:

```python
RunnableWithMessageHistory(
    executor,
    get_session_history,          # factory: conversation_id -> history
    input_messages_key="input",
    history_messages_key="chat_history",
)
```

Every call automatically loads prior messages for the given
`conversation_id`, injects them into the prompt via the
`MessagesPlaceholder(variable_name="chat_history")` slot in
`CHAT_AGENT_PROMPT`, and persists new messages after the run completes.
Because memory is SQLite-backed rather than in-process, conversations
survive server restarts and are queryable (`routers/memory.py`
implements history browsing and full-text search).

---

## 4. Tools & Tool Calling

A **tool** is a typed function the model can choose to call instead of
answering directly - e.g. "search the web" or "evaluate this expression".
Each tool in `services/toolbox.py` is defined as a `StructuredTool` with
a Pydantic `args_schema`, which lets the LLM know exactly what arguments
it must supply, and lets FastAPI/Pydantic validate them.

Six tools are implemented:

| Tool | Purpose | Implementation |
|---|---|---|
| `web_search` | Current information from the public web | DuckDuckGo HTML scrape (or SerpAPI if `SERPAPI_API_KEY` is set) |
| `calculator` | Arithmetic | AST-based safe expression evaluator (no `eval()`) |
| `wikipedia_lookup` | Encyclopedic background | Wikipedia REST API |
| `read_pdf` | Extract text from a PDF | `pypdf`, supports local paths and URLs |
| `summarize_text` | Condense long text | LLM chain using `SUMMARIZATION_PROMPT` |
| `translate_text` | Translate text | LLM chain using `TRANSLATION_PROMPT` |

**Tool calling** is the mechanism by which the LLM decides, given the
tool schemas and the conversation so far, which tool(s) to invoke and
with what arguments. LangChain's `create_tool_calling_agent()` builds an
agent around this mechanism; `AgentExecutor` then runs the loop of
"model proposes a tool call -> tool executes -> result fed back to model"
until the model produces a final answer or `max_iterations` is reached.

---

## 5. Agents & Agent Planning

An **agent** is an LLM used in a loop with access to tools, deciding at
each step what to do next, rather than following a hardcoded script. This
project uses two agent constructs:

1. **Chat agent** (`get_chat_agent_with_memory`) - a general-purpose
   `AgentExecutor` used by `/api/chat`. Good for single-turn Q&A with
   opportunistic tool use.

2. **Research workflow** (`build_research_graph`) - a **LangGraph**
   `StateGraph` implementing the explicit five-stage pipeline the product
   specifies:

   ```
   User Question -> Planning -> Tool Selection -> Tool Execution -> Reasoning -> Final Answer
   ```

   Each stage is its own graph node in `services/agent.py`:

   | Stage | Node function | What happens |
   |---|---|---|
   | Planning | `_planning_node` | LLM decomposes the topic into 2-6 sub-questions (count depends on `depth`) |
   | Tool Selection + Execution | `_tool_selection_and_execution_node` | For each sub-question, a tool-calling `AgentExecutor` decides which tools to call and executes them |
   | Reasoning | `_reasoning_node` | LLM synthesizes all notes into one coherent narrative, flagging gaps/disagreements |
   | Final Answer | `_finalize_node` | Bookkeeping; hands off to `report_generator.py` for structured formatting |

   LangGraph was chosen over a plain chain for this workflow because it
   makes the multi-stage structure explicit and inspectable (each node
   has a name, the edges are declared, and the whole graph can be
   visualized or extended - e.g. adding a conditional "needs more
   research" loop back to Tool Execution - without restructuring the
   code).

---

## 6. Prompt Engineering / Prompt Templates

All prompts live in `services/prompt_templates.py` as `ChatPromptTemplate`
objects, rather than being inlined into business logic. This:

* makes prompts easy to review/version independently of code changes
* keeps role structure (`system` / `human` / `MessagesPlaceholder`)
  explicit and consistent
* allows the same template to be reused across chains

Each prompt follows a consistent pattern: a system message establishing
role + constraints, followed by templated human input, followed (for
agents) by placeholders for chat history and the agent's tool-use
scratchpad.

---

## 7. Structured Output

For the final report, free-form text is insufficient - the UI needs
discrete fields (executive summary, findings, pros, cons, etc.) it can
render and export reliably. `services/report_generator.py` uses
LangChain's `.with_structured_output(StructuredReport)`, which:

1. Converts the `StructuredReport` Pydantic model (`schemas.py`) into a
   JSON schema
2. Instructs the model (via function calling / structured output mode)
   to return data conforming to that schema
3. Parses the response directly into a `StructuredReport` instance -
   no manual JSON parsing or regex needed

```python
structured_llm = llm.with_structured_output(StructuredReport)
chain = REPORT_PROMPT | structured_llm
report: StructuredReport = chain.invoke({...})
```

The result is then rendered to Markdown by `render_markdown()`, and
persisted to the `reports` table as both structured JSON columns and a
pre-rendered `markdown` column (so exports never need to re-run the LLM).

---

## 8. Streaming

`/api/chat/stream` demonstrates token/event streaming using LangChain's
`.astream()` on the memory-wrapped agent:

```python
async for chunk in agent.astream({"input": message}, config=...):
    if "actions" in chunk:
        ...  # a tool is about to be called
    if "output" in chunk:
        ...  # (partial) final output
```

Chunks are re-emitted to the browser as Server-Sent Events (`event:
tool_call`, `event: token`, `event: done`, `event: error`). The frontend
(`static/js/app.js`, `Api.postStream`) reads the `fetch` response body as
a stream and parses SSE frames manually (native `EventSource` only
supports GET requests, and this endpoint needs a JSON POST body).

---

## 9. The OpenAI Responses API

`services/agent.py::get_chat_model()` constructs the shared `ChatOpenAI`
instance with `use_responses_api=True` (configurable via
`OPENAI_USE_RESPONSES_API` in `.env`). This routes requests through
OpenAI's newer `/v1/responses` endpoint instead of `/v1/chat/completions`,
while keeping the exact same LangChain `ChatModel` interface used
everywhere else in the app (chains, agents, structured output, and
streaming all continue to work unmodified). This is intentional: the
Responses API is additive infra, not something the rest of the codebase
needs to special-case.

---

## 10. Data model

See `database.py` for the full schema. Summary:

* **conversations** - one row per chat thread
* **messages** - one row per chat turn, FK to `conversations`
* **research_requests** - one row per research job (`pending` -> `running`
  -> `completed`/`failed`)
* **reports** - one row per generated report, FK to `research_requests`,
  storing both structured fields (JSON-encoded lists) and the final
  rendered Markdown

`models.py` provides light dataclasses (`Conversation`, `Message`,
`ResearchRequest`, `Report`) with `from_row()` constructors, kept
deliberately separate from the Pydantic API schemas in `schemas.py` so
persistence shape and API contract can evolve independently.

---

## 11. Why not just one big agent?

A single agent with all tools could technically handle both chat and
long-form research, but splitting them clarifies responsibilities:

* The **chat agent** optimizes for low-latency, single-turn, memory-aware
  Q&A.
* The **research graph** optimizes for thoroughness and structure: an
  explicit plan, sub-question-scoped tool execution (each sub-question
  gets its own tool-calling sub-agent), an explicit synthesis step, and a
  strict output schema for the final artifact.

This separation also matches the product requirement of an inspectable,
five-stage workflow rather than an opaque single LLM call.
