# PROJECT_REVIEW.md

Audit date: 2026-08-02
Scope: Full review of the `ai-research-assistant` project as uploaded.
**No source files were modified as part of this review.**

---

## 0. Urgent - Credential Exposure

**Severity: High**

The included `.env` file contains a live-looking OpenAI API key
(`OPENAI_API_KEY=sk-proj-...`). Because this file was bundled into the
zip and uploaded, that key should be treated as **compromised** - revoke
it at platform.openai.com and generate a new one before continuing to
use this project. This key is **not reproduced anywhere in this
report** or in any other generated file.

Why it matters: an exposed key lets anyone spend against your OpenAI
account, potentially generating real charges, until it's revoked.

Recommended improvement: revoke the current key immediately, generate a
new one, store it only in a local, git-ignored `.env`, and set a
spending limit on the OpenAI account as a safety net.

---

## 1. Missing Standard Repository Files

Per the audit checklist, the following files were checked for:

| File | Present? |
|---|---|
| `README.md` | ✅ Yes (567 lines, thorough) - no new README was generated, per instructions |
| `LICENSE` | ✅ Yes (MIT) |
| `.gitignore` | ❌ **Missing** |
| `requirements.txt` | ✅ Yes |
| `pyproject.toml` | ❌ **Missing** |
| `.env.example` | ❌ **Missing** |

As instructed, these missing files were **not** generated. Details on
why each should exist:

### `.gitignore` - Missing

**Why it should exist:** Without it, running `git add .` will happily
stage the `.env` file (containing secrets), the `data/app.db` SQLite
database (containing user conversation history), and all
`__pycache__/`, `.pytest_cache/`, and `.venv/` folders. This is the
single highest-impact missing file in the project - it is the
mechanism that would have prevented the credential exposure described
in Section 0 from ever reaching a public repository.

**Why it's useful:** Keeps the repository clean, prevents accidental
secret leaks, and keeps clone/checkout sizes small by excluding
generated/virtual-environment files.

Interestingly, `README.md`'s documented folder structure already lists
a `.gitignore` as if it exists - it does not currently exist on disk,
so the README and the actual file tree have drifted apart here.

### `pyproject.toml` - Missing

**Why it should exist:** This project currently only has
`requirements.txt` for dependency management. A `pyproject.toml` is the
modern Python standard (PEP 517/518) for declaring project metadata,
dependencies, build system, and tool configuration (e.g. `black`,
`ruff`, `mypy`, `pytest`) in one place. It also lets the project be
installed as a proper package (`pip install .`) and published if
desired.

**Why it's useful:** Consolidates configuration that is currently
spread across `requirements.txt` and `pytest.ini`; makes the project
easier to package, lint, and type-check consistently; is expected by
many modern tools and by contributors coming from current Python
tooling conventions.

### `.env.example` - Missing

**Why it should exist:** `README.md` explicitly instructs new users to
run `cp .env.example .env` (see the "API Keys" section), but no
`.env.example` file exists in the repository - that instruction
currently cannot be followed. This is a broken onboarding step.

**Why it's useful:** Lets new contributors know exactly which
environment variables the app needs, with safe placeholder values,
without ever risking a real secret being committed. It's the standard,
safe alternative to sharing a real `.env` file (which is exactly the
mistake described in Section 0).

---

## 2. Code Review

### 2.1 Bugs / Logic Errors

| Severity | Issue |
|---|---|
| Low | `main.py` uses the deprecated FastAPI `@app.on_event("startup")` decorator instead of the modern `lifespan` context-manager API. It still works but emits a deprecation warning and will be removed in a future FastAPI major version. **Recommendation:** migrate to `lifespan`. |
| Low | `services/agent.py::get_chat_model()` falls back to the literal string `"sk-placeholder"` when no API key is set, purely so `ChatOpenAI` doesn't fail to construct. This means the app can start and appear "configured" even with no real key, and the failure only surfaces later, mid-request, as an opaque `401` from OpenAI. **Recommendation:** keep the placeholder for constructor safety, but have `main.py`'s existing startup warning be more prominent (e.g. also block/flag research job creation with a clear 400 error rather than letting it fail deep in a background task). |
| Low | `services/agent.py::_build_chat_agent_executor()` and `get_chat_model()` are decorated with `@lru_cache`, so they are built once per process using whatever `Settings` were active at first call. If a deployment changes `.env` and reloads settings via `get_settings.cache_clear()` (as tests do), the *agent* cache is not cleared alongside it, so stale settings (e.g. an old model name) could persist. Low impact in the current single-process, restart-on-change dev workflow. |

### 2.2 Security Issues

| Severity | Issue |
|---|---|
| High | Real API key committed to `.env` and shipped inside the project archive (see Section 0). |
| Medium | No `.gitignore`, so nothing currently stops `.env`, `data/app.db` (conversation history), or `__pycache__` from being committed if this project is put under Git (see Section 1). |
| Low | `app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins_list, allow_credentials=True, ...)` combined with `allow_methods=["*"]` and `allow_headers=["*"]` is permissive. It's fine for local development against the two localhost origins in the default `.env`, but if `CORS_ORIGINS` is ever widened (e.g. `*`) in a real deployment while `allow_credentials=True` is set, that's a well-known unsafe combination. **Recommendation:** document that `CORS_ORIGINS` must stay an explicit allowlist in production. |
| Low | `services/toolbox.py::_calculator` avoids `eval()` in favor of AST whitelisting - this is good practice and was verified safe against the included test (`test_calculator_rejects_unsafe_expressions`). No issue here, noted as a positive. |
| Low | The `web_search` tool scrapes `html.duckduckgo.com`; scraping is inherently fragile if DuckDuckGo changes markup, but is not itself a security issue - just a maintainability one (see 2.7). |

### 2.3 Architecture & Folder Structure

**Severity: Low.** The architecture is clean and conventional for a
FastAPI project: routers thin and HTTP-focused, business logic in
`services/`, persistence isolated in `database.py`/`models.py`, API
contracts isolated in `schemas.py`. This separation is a genuine
strength of the project, not an issue - noted for completeness since
the audit checklist asks for it to be evaluated.

One minor note: `routers/reports.py` and `routers/research.py` each
define their own private `_report_to_schema()` helper with identical
logic (see Section 2.4 - duplicate code).

### 2.4 Duplicate / Dead / Unused Code

| Severity | Issue |
|---|---|
| Low | `_report_to_schema()` is defined identically in both `routers/reports.py` and `routers/research.py`. **Recommendation:** move it to a shared location (e.g. a method on `Report` in `models.py`, or a small `routers/_mappers.py`). |
| Low | `schemas.py::ResearchDepth` is defined with a docstring stating "Not used directly as a field type, kept for documentation purposes" - this is effectively dead code today. **Recommendation:** either wire it up as an actual `Literal["quick","standard","deep"]` type alias used by `ResearchRequestCreate.depth`, or remove it. |
| Low | `__pycache__/` directories are included in the uploaded archive (e.g. `services/__pycache__/agent.cpython-312.pyc`). These are build artifacts, not source, and should never be part of a distributed project - this is exactly what a `.gitignore` (Section 1) would normally prevent from being committed. |

### 2.5 Documentation & Comments

**Severity: Low.** Documentation is a strength here, not a weakness -
every module has a clear module-level docstring explaining its purpose,
`docs/architecture.md` gives a deep-dive, and `README.md` is unusually
thorough (arguably one of the most complete README files typically seen
in a project this size). No missing-documentation issues were found in
the reviewed files.

One small inconsistency: `README.md`'s "Folder Structure" section lists
`.gitignore` and `.env.example` as if present (see Section 1) - this
should be corrected once those files are added, or the README will keep
misleading new contributors.

### 2.6 Naming Conventions

**Severity: Low.** Naming is consistent and idiomatic throughout
(`snake_case` for functions/variables, `PascalCase` for classes,
descriptive module names). No issues found.

### 2.7 Dependency Issues

| Severity | Issue |
|---|---|
| Low | All dependencies in `requirements.txt` are pinned to exact versions (e.g. `fastapi==0.115.0`), which is good for reproducibility but means security patches won't be picked up automatically. **Recommendation:** periodically run `pip list --outdated` and bump pinned versions deliberately. |
| Low | The `web_search` tool depends on scraping `html.duckduckgo.com`'s HTML structure (via BeautifulSoup selectors like `.result`, `.result__a`). This isn't a version-pin issue, but is a soft external dependency that can silently break if DuckDuckGo changes their markup, with no compile-time way to detect it. The code already has a documented SerpAPI fallback path, which is a good mitigation if reliability matters more than $0 cost. |

### 2.8 Performance & Scalability

| Severity | Issue |
|---|---|
| Low | `database.py` uses raw SQLite with WAL mode enabled - a reasonable choice for a single-instance app, and the code already documents (in both `database.py`'s docstring and `README.md`'s Deployment section) that PostgreSQL should replace it for multi-worker/multi-instance production deployments. This is appropriately scoped for a reference/local project rather than a genuine issue. |
| Low | `services/research_service.py::ResearchService.run()` executes the entire LangGraph workflow (planning + N sub-question tool-calling agent runs + reasoning + structured-output generation) synchronously inside a single FastAPI `BackgroundTask`. For "deep" mode (6 sub-questions), this means 6 sequential agent runs rather than parallel ones, which is slower than necessary. **Recommendation:** consider running sub-question research concurrently (e.g. `asyncio.gather` with an async agent executor) to reduce total research time. |

### 2.9 Error Handling & Logging

**Severity: Low.** Error handling is generally solid: routers convert
exceptions to appropriate `HTTPException`s, `ResearchService.run()`
persists `failed` status with the error message rather than losing it
silently, and logging is configured centrally in `main.py` with a
consistent format. No missing-error-handling issues of note were found
in the reviewed code paths.

### 2.10 Type Hints

**Severity: Low.** Type hints are used consistently across the
codebase (function signatures, Pydantic models, dataclasses, and
`TypedDict` for the LangGraph state). This is a strength, not a gap.

### 2.11 Testing

**Severity: Low.** The project includes a reasonable pytest suite
(`tests/test_health.py`, `test_memory.py`, `test_report_generator.py`,
`test_toolbox.py`) covering the health endpoint, conversation memory
persistence, markdown rendering, and the safe calculator. Notably
**absent**: tests for the router layer beyond `/api/health` (e.g. no
tests exercise `/api/chat`, `/api/research`, or `/api/reports`), and no
tests cover the LangGraph workflow itself (understandably, since it
requires a live LLM - the tests currently avoid network/LLM-dependent
paths entirely, which is a reasonable trade-off but leaves a coverage
gap). **Recommendation:** consider adding tests that mock the LLM layer
(e.g. via LangChain's fake/test chat models) to exercise `/api/chat`
and `/api/research` end-to-end without needing a real API key.

---

## 3. GitHub Readiness Review

| Check | Status | Notes |
|---|---|---|
| Repository cleanliness | ⚠️ Needs work | `__pycache__/` folders and a `Screenshot 2026.png` are present in the working tree; a stray `ai-research-assistant.zip` (the original upload) was also found inside the extracted project folder. None of this belongs in version control. |
| Documentation | ✅ Good | README and architecture docs are thorough. |
| Code quality | ✅ Good | See Section 2 - mostly low-severity, polish-level findings. |
| Security | ❌ **Not ready** | Real API key present in `.env` (Section 0). Must be rotated and the file excluded from any commit before pushing anywhere public. |
| `.gitignore` usage | ❌ **Missing entirely** | See Section 1. |
| API key exposure | ❌ **Confirmed exposed** | See Section 0. |
| Sensitive files | ⚠️ | `.env` (secrets) and `data/app.db` (would contain real user conversation history once the app is used) both need to be excluded via `.gitignore`. |
| Temporary / cache files | ❌ Present | `__pycache__/` directories throughout; should be removed and excluded. |
| Generated files | ⚠️ | `Screenshot 2026.png` looks like a working screenshot, not a stray temp file, but confirm it's meant to be tracked (e.g. referenced from README) before committing it. |
| Virtual environments | ✅ N/A | No `.venv` folder was included in the upload - good, just make sure it stays excluded going forward. |

**Bottom line:** the project is **not yet safe to push to a public
GitHub repository** in its current state. Before pushing:

1. Revoke the exposed OpenAI key and put a new one only in a local,
   untracked `.env` (Section 0).
2. Add a `.gitignore` covering at minimum: `.env`, `__pycache__/`,
   `*.pyc`, `.venv/`, `data/`, `.pytest_cache/`, `*.db`.
3. Remove the stray `ai-research-assistant.zip` from the project
   folder - it's the original archive, not a source file.
4. Add a real `.env.example` so the README's setup instructions become
   accurate again.

---

## 4. Repository Size Audit

| Metric | Result | Recommendation threshold | Status |
|---|---|---|---|
| Total on-disk size (excluding `.venv`, `data/`) | ~308 KB | < 20 MB | ✅ Well within limits |
| Total file count (excluding `.venv`, `__pycache__`) | ~40 files | < 100 files | ✅ Well within limits |

The project is small and well within GitHub's recommended limits by a
wide margin - no size-related optimizations are necessary. The only
size-adjacent recommendation is the cleanliness item already noted in
Section 3: exclude `__pycache__/` and the stray `.zip` file, both of
which add unnecessary (if small) bulk and noise to a future commit
history.

---

## 5. Summary

This is a well-structured, well-documented reference project overall -
clean layered architecture, consistent typing, centralized
configuration and prompts, and a reasonable test suite. The issues
found are overwhelmingly **Low severity, polish-level items** (a couple
of duplicated helper functions, a deprecated FastAPI startup hook, some
dead code, pinned-but-aging dependencies).

The one item that needs immediate action before this project goes
anywhere public is **Section 0 / Section 1**: a real OpenAI API key is
present in `.env`, and there is no `.gitignore` to have prevented it
(or the local SQLite database) from being committed. Rotate the key and
add a `.gitignore` before doing anything else with this project.

No files were modified as part of this review, per the audit
instructions. `INSTRUCTION.md` and the two startup scripts
(`Start App.bat`, `Start App (Mac).command`) were generated separately
as requested.
