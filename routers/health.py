"""
routers/health.py
==================
Simple liveness/readiness endpoint used by monitoring, load balancers,
and the VS Code REST client for a quick sanity check.
"""

from __future__ import annotations

from fastapi import APIRouter

from config import get_settings
from schemas import HealthResponse

router = APIRouter(prefix="/api/health", tags=["Health"])

APP_VERSION = "1.0.0"


@router.get("", response_model=HealthResponse, summary="Health check")
def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        version=APP_VERSION,
        environment=settings.app_env,
        openai_configured=bool(settings.openai_api_key),
    )
