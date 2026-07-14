"""
routers/reports.py
===================
Read and export previously generated research reports.

Supports exporting a report as:
  * markdown (.md)
  * plain text (.txt)
  * JSON (.json)
"""

from __future__ import annotations

import json
from typing import List

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse, Response

from schemas import ReportListItemSchema, ReportSchema
from services.research_service import ResearchService

router = APIRouter(prefix="/api/reports", tags=["Reports"])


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


@router.get("", response_model=List[ReportListItemSchema], summary="List all reports")
def list_reports() -> List[ReportListItemSchema]:
    reports = ResearchService.list_reports()
    return [
        ReportListItemSchema(
            id=r.id,
            topic=r.topic,
            created_at=r.created_at,
            executive_summary=r.executive_summary,
        )
        for r in reports
    ]


@router.get("/{report_id}", response_model=ReportSchema, summary="Get a single report")
def get_report(report_id: str) -> ReportSchema:
    report = ResearchService.get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return _report_to_schema(report)


@router.get("/{report_id}/export", summary="Export a report as markdown/text/json")
def export_report(
    report_id: str,
    fmt: str = Query("markdown", pattern="^(markdown|txt|json)$"),
) -> Response:
    report = ResearchService.get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")

    safe_topic = "".join(c if c.isalnum() or c in " -_" else "" for c in report.topic).strip()
    safe_topic = safe_topic.replace(" ", "_") or "report"

    if fmt == "json":
        content = json.dumps(_report_to_schema(report).model_dump(), indent=2)
        return Response(
            content=content,
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_topic}.json"'},
        )

    if fmt == "txt":
        return PlainTextResponse(
            content=report.markdown,
            headers={"Content-Disposition": f'attachment; filename="{safe_topic}.txt"'},
        )

    # default: markdown
    return Response(
        content=report.markdown,
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{safe_topic}.md"'},
    )
