# AI Research Assistant

> **Live demo:** [ai-research-assistant-v84k.onrender.com](https://ai-research-assistant-v84k.onrender.com) · **Repository:** [OlehDatsyk/ai-research-assistant](https://github.com/OlehDatsyk/ai-research-assistant)
>
> Hosted on Render's free plan, so the first visit after a quiet spell can take up to a minute while the service wakes up.

A production-grade AI Research Assistant built with **FastAPI**, **LangChain**,
**LangGraph**, and the **OpenAI Responses API**. It researches topics using a
tool-calling agent workflow, remembers conversation history in SQLite,
and produces structured, exportable Markdown research reports with
citations - all through a clean, responsive, dark-mode-capable web UI.

```
User Question -> Planning -> Tool Selection -> Tool Execution -> Reasoning -> Final Answer
```

---

## Table of Contents

1. [Concepts](#concepts)
   - [What is LangChain](#what-is-langchain)
   - [What are Chains](#what-are-chains)
   - [What are AI Agents](#what-are-ai-agents)
   - [What is Memory](#what-is-memory)
   - [What are Tools](#what-are-tools)
   - [Prompt Templates](#prompt-templates)
2. [Architecture](#architecture)
3. [Folder Structure](#folder-structure)
4. [Installation](#installation)
5. [Visual Studio Code Setup](#visual-studio-code-setup)
6. [Python Installation](#python-installation)
7. [Virtual Environment](#virtual-environment)
8. [Dependencies](#dependencies)
9. [API Keys](#api-keys)
10. [Running FastAPI](#running-fastapi)
11. [Swagger / API Docs](#swagger--api-docs)
12. [Running Tests](#running-tests)
13. [Example Workflows](#example-workflows)
14. [Example Reports](#example-reports)
15. [Troubleshooting](#troubleshooting)
16. [Deployment](#deployment)
17. [Future Improvements](#future-improvements)
18. [License](#license)

---

## Concepts

### What is LangChain

[LangChain](https://python.langchain.com/) is a framework for building
applications powered by large language models (LLMs). It standardizes
common building blocks - prompt templates, chat models, output parsers,
memory, tools, and agents - behind consistent interfaces, and provides
the **LangChain Expression Language (LCEL)**, which lets you compose
those building blocks with the `|` (pipe) operator, similar to Unix
pipes. This project uses LangChain for prompt management, the tool belt,
the conversational agent, and structured output parsing.

### What are Chains

A **chain** is a sequence of composable steps - most simply, a prompt
template piped into a chat model:

```python
chain = REPORT_PROMPT | structured_llm
result = chain.invoke({"topic": topic, "research_notes": notes})
```

Chains let you build reliable, reusable pipelines instead of hand-rolling
prompt formatting and API calls every time. See
[`services/prompt_templates.py`](services/prompt_templates.py) for all
templates and [`docs/architecture.md`](docs/architecture.md#2-chains)
for where each chain is used.

### What are AI Agents

An **agent** is an LLM operating in a loop with access to a set of tools,
deciding at each step whether to call a tool or produce a final answer,
based on the model's own reasoning rather than a fixed script. This
project has two agents:

- A **conversational agent** (`services/agent.py::get_chat_agent_with_memory`)
  used by the chat interface, built with LangChain's
  `create_tool_calling_agent` + `AgentExecutor`.
- A **research agent workflow** (`services/agent.py::build_research_graph`)
  built with **LangGraph**, implementing the explicit
  Planning -> Tool Selection -> Tool Execution -> Reasoning -> Final Answer
  pipeline as a graph of discrete, inspectable nodes.

### What is Memory

**Memory** lets an LLM application recall earlier parts of a
conversation. Without it, every request is stateless. This project
implements a custom, SQLite-backed `BaseChatMessageHistory`
(`services/memory.py::SQLiteChatMessageHistory`), wired into the chat
agent via LangChain's `RunnableWithMessageHistory`. Because it's backed
by a real database (not an in-process buffer), conversation history
survives server restarts and is fully browsable/searchable from the
**History & Reports** dashboard.

### What are Tools

**Tools** are typed functions an LLM can choose to call to gather
information or perform actions it can't do purely from its own
knowledge. This project implements six tools in
[`services/toolbox.py`](services/toolbox.py):

| Tool | What it does |
|---|---|
| 🔎 **Web Search** | Searches the public web (DuckDuckGo HTML, or SerpAPI if configured) |
| 🧮 **Calculator** | Safely evaluates arithmetic expressions (AST-based, no `eval()`) |
| 📚 **Wikipedia** | Looks up encyclopedic background via the Wikipedia REST API |
| 📄 **PDF Reader** | Extracts text from a local or remote PDF (`pypdf`) |
| ✂️ **Summarizer** | LLM-backed text summarization to a target length |
| 🌐 **Translator** | LLM-backed translation to any target language |

### Prompt Templates

All prompts are centralized in
[`services/prompt_templates.py`](services/prompt_templates.py) as
LangChain `ChatPromptTemplate` objects - separate from business logic, so
they're easy to review, test, and iterate on independently. Templates
exist for: the chat agent system prompt, research planning, the
per-sub-question research agent, final report generation (structured
output), summarization, and translation.

---

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for the full writeup,
covering chains, memory, tool calling, agent planning, prompt
engineering, streaming, structured output, and the Responses API in
detail, with references to the exact files/functions implementing each
concept.

**Request flow at a glance:**

```
Browser (templates/ + static/js/app.js)
   │  fetch() / SSE
   ▼
FastAPI routers (routers/*.py)
   │
   ├── routers/chat.py -> services/agent.py (chat agent + memory)
   ├── routers/research.py -> services/research_service.py
   │ -> services/agent.py (LangGraph)
   │ -> services/report_generator.py
   ├── routers/reports.py -> services/research_service.py
   ├── routers/memory.py -> services/memory.py
   └── routers/health.py -> config.py
   │
   ▼
database.py (SQLite) <- models.py (row dataclasses)
```

---

## Folder Structure

```
ai-research-assistant/
├── README.md
├── LICENSE
├── .gitignore
├── requirements.txt
├── .env.example
├── main.py # FastAPI app entrypoint
├── config.py # Pydantic settings (env vars)
├── database.py # SQLite connection + schema
├── models.py # Internal dataclasses (DB rows)
├── schemas.py # Pydantic API request/response models
├── routers/
│   ├── research.py # POST/GET /api/research
│   ├── chat.py # POST /api/chat, /api/chat/stream
│   ├── reports.py # GET /api/reports, export
│   ├── memory.py # Conversation history + search
│   └── health.py # GET /api/health
├── services/
│   ├── research_service.py # Orchestrates research jobs
│   ├── agent.py # LangChain agent + LangGraph workflow
│   ├── memory.py # SQLite-backed chat memory
│   ├── toolbox.py # 6 LangChain tools
│   ├── prompt_templates.py # All prompts
│   └── report_generator.py # Structured output -> Markdown
├── templates/
│   ├── index.html # Chat + Research workspace
│   ├── dashboard.html # History & reports dashboard
│   └── report.html # Single report viewer/exporter
├── static/
│   ├── css/style.css # Design system (light/dark)
│   └── js/
│       ├── app.js # Frontend application logic
│       └── theme.js # Dark mode toggle
├── tests/ # Pytest unit tests
└── docs/
    └── architecture.md # Deep-dive architecture doc
```

---

## Installation

### Prerequisites

- Python 3.12+
- An OpenAI API key ([platform.openai.com](https://platform.openai.com/))
- (Optional) Visual Studio Code with the Python extension

### 1. Clone the repository

```bash
git clone https://github.com/your-username/ai-research-assistant.git
cd ai-research-assistant
```

---

## Visual Studio Code Setup

1. Open the folder in VS Code:

   ```bash
   code .
   ```

2. Install the **Python** extension (`ms-python.python`) if you don't
   already have it - VS Code will prompt you when you open a `.py` file.

3. Select the interpreter: `Cmd/Ctrl+Shift+P` -> **Python: Select
   Interpreter** -> choose the `.venv` you create below.

4. (Optional) Create `.vscode/launch.json` for one-click debugging:

   ```json
   {
     "version": "0.2.0",
     "configurations": [
       {
         "name": "FastAPI: main.py",
         "type": "debugpy",
         "request": "launch",
         "module": "uvicorn",
         "args": ["main:app", "--reload"],
         "jinja": true
       }
     ]
   }
   ```

5. Press `F5` to run with the debugger attached, or use the integrated
   terminal (`` Ctrl+` ``) with the commands below.

---

## Python Installation

Verify you have Python 3.12 or newer:

```bash
python3 --version
```

If not installed:

- **macOS**: `brew install python@3.12`
- **Windows**: download from [python.org](https://www.python.org/downloads/) (check "Add Python to PATH" during install)
- **Linux**: `sudo apt install python3.12 python3.12-venv`

---

## Virtual Environment

Always use a virtual environment to isolate dependencies:

```bash
# Create
python3 -m venv .venv

# Activate - macOS/Linux
source .venv/bin/activate

# Activate - Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Activate - Windows (cmd.exe)
.venv\Scripts\activate.bat
```

You'll know it's active when your shell prompt is prefixed with
`(.venv)`.

---

## Dependencies

Install all dependencies with:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

Key packages: `fastapi`, `uvicorn`, `langchain`, `langchain-openai`,
`langgraph`, `openai`, `pydantic`, `pydantic-settings`, `httpx`,
`python-dotenv`, `beautifulsoup4`, `pypdf`, `wikipedia`, `jinja2`.

---

## API Keys

1. Copy the example environment file:

   ```bash
   cp .env.example .env
   ```

2. Open `.env` and set your OpenAI key:

   ```env
   OPENAI_API_KEY=sk-your-real-key-here
   ```

3. (Optional) Set `SERPAPI_API_KEY` if you have a
   [SerpAPI](https://serpapi.com/) key and want higher-quality web
   search results than the built-in DuckDuckGo fallback.

4. Review other settings in `.env` - model name, temperature, agent
   iteration limits, CORS origins, etc. - and adjust as needed. See
   `config.py` for the full list and defaults.

> **Never commit your `.env` file.** It's already excluded via
> `.gitignore`.

---

## Running FastAPI

With your virtual environment active and `.env` configured:

```bash
uvicorn main:app --reload
```

or simply:

```bash
python main.py
```

The app starts at **http://localhost:8000**:

- `/` - chat + research workspace
- `/dashboard` - conversation history and report browser
- `/reports/{id}` - a single rendered report with export buttons
- `/docs` - interactive Swagger UI
- `/redoc` - ReDoc API reference
- `/api/health` - health check

On first run, `main.py`'s startup hook calls `database.init_db()`, which
creates `data/app.db` and all required tables automatically - no manual
migration step needed.

---

## Swagger / API Docs

FastAPI auto-generates interactive API documentation from the route
definitions and Pydantic schemas in this project. Once the server is
running, open:

```
http://localhost:8000/docs
```

From there you can expand any endpoint (e.g. `POST /api/research`),
click **Try it out**, fill in a JSON body, and execute requests directly
from the browser - useful for testing the agent workflow without
building UI first. A machine-readable OpenAPI schema is also available
at `/openapi.json`, and a static-friendly reference UI at `/redoc`.

---

## Running Tests

```bash
pip install -r requirements.txt
python -m pytest
```

The 13 tests use a temporary SQLite database and a placeholder OpenAI
key and make no network calls, so they run offline. GitHub Actions runs
them on every push to `main` and every pull request.

---

## Example Workflows

### 1. Quick chat question

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is the current inflation rate in the US?"}'
```

The chat agent decides it needs current data, calls the `web_search`
tool, and returns a grounded answer plus which tools it used.

### 2. Start a research job

```bash
curl -X POST http://localhost:8000/api/research \
  -H "Content-Type: application/json" \
  -d '{"topic": "Small modular nuclear reactors and grid decarbonization", "depth": "standard"}'
```

Response (`202 Accepted`):

```json
{
  "id": "b1f0b8b0-...",
  "topic": "Small modular nuclear reactors and grid decarbonization",
  "status": "pending",
  "depth": "standard",
  ...
}
```

Poll for completion:

```bash
curl http://localhost:8000/api/research/b1f0b8b0-...
```

Once `status` is `"completed"`, the response includes the full
structured `report` object. Behind the scenes, this single request ran
the entire LangGraph workflow: planning sub-questions, running a
tool-calling agent per sub-question, synthesizing the findings, and
generating a structured report via `with_structured_output`.

### 3. Export a report

```bash
curl -O -J "http://localhost:8000/api/reports/{report_id}/export?fmt=markdown"
```

`fmt` accepts `markdown`, `txt`, or `json`.

### 4. Search conversation history

```bash
curl "http://localhost:8000/api/memory/search?q=inflation"
```

---

## Example Reports

Every generated report follows this structure (see
`services/report_generator.py::render_markdown`):

```markdown
# Research Report: Small modular nuclear reactors and grid decarbonization

## Executive Summary
A concise 2-4 sentence overview of the topic and the report's conclusion.

## Key Findings
- Bullet-pointed, high-signal facts uncovered during research
- ...

## Detailed Analysis
Multi-paragraph analysis synthesizing all research notes into a
cohesive narrative, including context, trends, and nuance.

## Pros
- Advantages / positive aspects relevant to the topic

## Cons
- Disadvantages, risks, or limitations

## Recommendations
- Actionable next steps or considerations

## Sources
- [Source title](https://example.com/source) - short note on relevance
```

The same structured data backs the rendered `/reports/{id}` page (with
dark mode and syntax-aware Markdown rendering) and the `.md` / `.txt` /
`.json` export formats.

---

## Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `OPENAI_API_KEY is not set` warning at startup | Copy `.env.example` to `.env` and set a real key |
| `401 Unauthorized` from chat/research endpoints | Invalid or expired OpenAI API key |
| `ModuleNotFoundError` on startup | Virtual environment not activated, or `pip install -r requirements.txt` not run |
| Research jobs stay `"pending"` forever | Check server logs - the background task likely raised an exception (often a missing/invalid API key) |
| Web search tool returns no results | DuckDuckGo occasionally rate-limits scraping; configure `SERPAPI_API_KEY` for a more reliable source |
| `sqlite3.OperationalError: database is locked` | Multiple processes writing concurrently; the app enables WAL mode to minimize this, but avoid running multiple `uvicorn` workers against the same SQLite file in production - use PostgreSQL instead (see Deployment) |
| Port 8000 already in use | `uvicorn main:app --reload --port 8001`, or stop the other process |
| CORS errors calling the API from another origin | Add your origin to `CORS_ORIGINS` in `.env` |
| Dark mode doesn't persist | Check that browser localStorage isn't blocked/cleared; theme is stored under the `ara-theme` key |

Enable verbose agent logging (prints each tool call and reasoning step
to the console) by setting in `.env`:

```env
AGENT_VERBOSE=true
LOG_LEVEL=DEBUG
```

---

## Deployment

This project is a standard ASGI app and deploys anywhere Uvicorn/
Gunicorn does. A few notes for production:

1. **Database**: SQLite is great for local development and small
   deployments. For multi-worker or multi-instance production
   deployments, swap `database.py`'s connection logic for PostgreSQL
   (e.g. via `asyncpg` + a connection pool) to avoid file-locking
   contention.

2. **Process manager**: run with Gunicorn + Uvicorn workers:

   ```bash
   pip install gunicorn
   gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8000
   ```

3. **Environment variables**: set `OPENAI_API_KEY` and friends via your
   platform's secret manager (never bake them into the image).

4. **Static files**: `static/` is served directly by FastAPI here; for
   high-traffic deployments, front it with a CDN or serve it from
   nginx/S3 instead.

5. **Containerization** (example `Dockerfile`):

   ```dockerfile
   FROM python:3.12-slim
   WORKDIR /app
   COPY requirements.txt .
   RUN pip install --no-cache-dir -r requirements.txt
   COPY . .
   ENV APP_HOST=0.0.0.0 APP_PORT=8000
   EXPOSE 8000
   CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
   ```

6. **Reverse proxy / TLS**: put nginx, Caddy, or a managed load balancer
   in front for HTTPS termination.

7. **Common targets**: Render, Railway, Fly.io, AWS ECS/Fargate, Azure
   Container Apps, and Google Cloud Run all work well with the Docker
   image above.

---

## Future Improvements

- [ ] Swap SQLite for PostgreSQL + SQLAlchemy for horizontally-scaled deployments
- [ ] Add a "critique / needs more research" conditional edge in the LangGraph workflow (loop back to Tool Execution when synthesis identifies gaps)
- [ ] WebSocket-based streaming as an alternative to SSE for bidirectional tool-call visibility
- [ ] PDF export of reports (in addition to Markdown/TXT/JSON)
- [ ] Per-user authentication and multi-tenant conversation isolation
- [ ] Pluggable vector-store memory for long-term semantic recall across conversations
- [ ] Rate limiting and request quotas on public deployments
- [ ] Automated evaluation harness for agent/report quality regression testing
- [ ] Additional tools: code execution sandbox, arXiv/PubMed search, image analysis

---

## License

This project is licensed under the [MIT License](LICENSE).
