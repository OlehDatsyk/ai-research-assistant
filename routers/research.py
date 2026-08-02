"""
routers/research.py
====================
Kicks off and tracks research jobs. Research is executed via a FastAPI
`BackgroundTask` so the initial POST returns immediately with a job id
that the frontend polls (GET /api/research/{id}) - mirroring how a real
production system would offload a multi-minute agent run.
"""

from __future__ import annotations

import logging
from typing import List

from fastapi import APIRouter, BackgroundTasks, HTTPException

from schemas import (
    ReportSchema,
    ResearchRequestCreate,
    ResearchResultSchema,
    ResearchStatusSchema,
)
from services.research_service import ResearchService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/research", tags=["Research"])


def _report_to_schema(report) -> ReportSchema:
    return ReportSchema(
        id=report.id,
        research_request_id=report.research_request_id,
        topic=report.topic,
        executive_summary=report.executive_summary,
        key_findings=report.key_findings,
        detailed_analysis=report.detailed_analysis,
        pros=report.pros,
        cons=report.cons,
        recommendations=report.recommendations,
        sources=report.sources,
        markdown=report.markdown,
        created_at=report.created_at,
    )


def _run_research_background(request_id: str) -> None:
    try:
        ResearchService.run(request_id)
    except Exception:  # already logged + persisted inside ResearchService.run
        pass


@router.post(
    "", response_model=ResearchStatusSchema, status_code=202, summary="Start a research job"
)
def start_research(
    payload: ResearchRequestCreate, background_tasks: BackgroundTasks
) -> ResearchStatusSchema:
    req = ResearchService.create_request(
        topic=payload.topic, depth=payload.depth, conversation_id=payload.conversation_id
    )
    background_tasks.add_task(_run_research_background, req.id)
    return ResearchStatusSchema(**req.__dict__)


@router.get("", response_model=List[ResearchStatusSchema], summary="List research jobs")
def list_research() -> List[ResearchStatusSchema]:
    requests = ResearchService.list_requests()
    return [ResearchStatusSchema(**r.__dict__) for r in requests]


@router.get(
    "/{request_id}", response_model=ResearchResultSchema, summary="Get research job status/result"
)
def get_research(request_id: str) -> ResearchResultSchema:
    req = ResearchService.get_request(request_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Research request not found")

    report = None
    if req.status == "completed":
        report_row = ResearchService.get_report_for_request(request_id)
        if report_row:
            report = _report_to_schema(report_row)

    return ResearchResultSchema(**req.__dict__, report=report)


@router.post(
    "/{request_id}/rerun",
    response_model=ResearchStatusSchema,
    status_code=202,
    summary="Re-run a research job",
)
def rerun_research(
    request_id: str, background_tasks: BackgroundTasks
) -> ResearchStatusSchema:
    req = ResearchService.get_request(request_id)
    if req is None:
        raise HTTPException(status_code=404, detail="Research request not found")

    ResearchService.update_status(request_id, "pending")
    background_tasks.add_task(_run_research_background, request_id)

    refreshed = ResearchService.get_request(request_id)
    return ResearchStatusSchema(**refreshed.__dict__)
