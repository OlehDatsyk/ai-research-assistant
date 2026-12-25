"""
main.py
=======
FastAPI application entrypoint for the AI Research Assistant.

Run locally with:

    uvicorn main:app --reload

Or simply:

    python main.py

Swagger UI is available at /docs, ReDoc at /redoc.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from config import get_settings
from database import init_db
from routers import chat, health, memory, reports, research

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("ai_research_assistant")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    on_startup()
    yield


app = FastAPI(
    lifespan=lifespan,
    title=settings.app_name,
    description=(
        "A professional AI Research Assistant built with FastAPI, LangChain, "
        "and LangGraph. Researches topics using tool-calling agents, "
        "generates structured Markdown reports, and remembers conversation "
        "history."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static assets (CSS/JS) and Jinja2 HTML templates for the built-in UI.
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# API routers
app.include_router(health.router)
app.include_router(chat.router)
app.include_router(research.router)
app.include_router(reports.router)
app.include_router(memory.router)


def on_startup() -> None:
    logger.info("Starting %s (env=%s)", settings.app_name, settings.app_env)
    init_db()
    if not settings.openai_api_key:
        logger.warning(
            "OPENAI_API_KEY is not set. Chat/research endpoints will fail until "
            "you configure it in your .env file."
        )


# ---------------------------------------------------------------------------
# HTML pages (server-rendered shell around the JS single-page app)
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index(request: Request):
    return templates.TemplateResponse(
        request, "index.html", {"app_name": settings.app_name}
    )


@app.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
def dashboard(request: Request):
    return templates.TemplateResponse(
        request, "dashboard.html", {"app_name": settings.app_name}
    )


@app.get("/reports/{report_id}", response_class=HTMLResponse, include_in_schema=False)
def report_view(request: Request, report_id: str):
    return templates.TemplateResponse(
        request,
        "report.html",
        {"app_name": settings.app_name, "report_id": report_id},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_debug,
    )
