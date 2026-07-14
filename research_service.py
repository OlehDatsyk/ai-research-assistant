"""
services/research_service.py
=============================
Orchestrates a full research run:

    1. Persist a `research_requests` row (status=pending)
    2. Execute the LangGraph research workflow (services/agent.py)
    3. Generate a structured report (services/report_generator.py)
    4. Persist the report and mark the request completed/failed

This module is the single place that ties the AI layer (agent/report
generator) to the persistence layer (database/models), keeping
routers thin and testable.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from database import get_connection
from models import Report, ResearchRequest, new_id, utcnow_iso
from services.agent import run_research_workflow
from services.report_generator import generate_report

logger = logging.getLogger(__name__)


class ResearchService:
    # ------------------------------------------------------------------
    # Persistence helpers
    # ------------------------------------------------------------------

    @staticmethod
    def create_request(
        topic: str, depth: str = "standard", conversation_id: Optional[str] = None
    ) -> ResearchRequest:
        req = ResearchRequest(topic=topic, depth=depth, conversation_id=conversation_id)
        with get_connection() as conn:
            conn.execute(
                "INSERT INTO research_requests "
                "(id, topic, status, depth, conversation_id, error_message, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    req.id,
                    req.topic,
                    req.status,
                    req.depth,
                    req.conversation_id,
                    req.error_message,
                    req.created_at,
                    req.updated_at,
                ),
            )
            conn.commit()
        return req

    @staticmethod
    def update_status(
        request_id: str, status: str, error_message: Optional[str] = None
    ) -> None:
        with get_connection() as conn:
            conn.execute(
                "UPDATE research_requests SET status = ?, error_message = ?, updated_at = ? "
                "WHERE id = ?",
                (status, error_message, utcnow_iso(), request_id),
            )
            conn.commit()

    @staticmethod
    def get_request(request_id: str) -> Optional[ResearchRequest]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM research_requests WHERE id = ?", (request_id,)
            ).fetchone()
        return ResearchRequest.from_row(row) if row else None

    @staticmethod
    def list_requests(limit: int = 50):
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM research_requests ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [ResearchRequest.from_row(r) for r in rows]

    @staticmethod
    def save_report(request_id: str, topic: str, report_dict: dict) -> Report:
        report = Report(
            research_request_id=request_id,
            topic=topic,
            executive_summary=report_dict["executive_summary"],
            key_findings=report_dict["key_findings"],
            detailed_analysis=report_dict["detailed_analysis"],
            pros=report_dict["pros"],
            cons=report_dict["cons"],
            recommendations=report_dict["recommendations"],
            sources=report_dict["sources"],
            markdown=report_dict["markdown"],
        )
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO reports (
                    id, research_request_id, topic, executive_summary, key_findings,
                    detailed_analysis, pros, cons, recommendations, sources, markdown, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report.id,
                    report.research_request_id,
                    report.topic,
                    report.executive_summary,
                    json.dumps(report.key_findings),
                    report.detailed_analysis,
                    json.dumps(report.pros),
                    json.dumps(report.cons),
                    json.dumps(report.recommendations),
                    json.dumps(report.sources),
                    report.markdown,
                    report.created_at,
                ),
            )
            conn.commit()
        return report

    @staticmethod
    def get_report_for_request(request_id: str) -> Optional[Report]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM reports WHERE research_request_id = ? "
                "ORDER BY created_at DESC LIMIT 1",
                (request_id,),
            ).fetchone()
        return Report.from_row(row) if row else None

    @staticmethod
    def get_report(report_id: str) -> Optional[Report]:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        return Report.from_row(row) if row else None

    @staticmethod
    def list_reports(limit: int = 50):
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM reports ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        return [Report.from_row(r) for r in rows]

    # ------------------------------------------------------------------
    # Orchestration
    # ------------------------------------------------------------------

    @classmethod
    def run(cls, request_id: str) -> Report:
        """Execute the full research workflow for a previously created
        `ResearchRequest`, synchronously. Intended to be called from a
        FastAPI BackgroundTask or directly for simplicity."""
        req = cls.get_request(request_id)
        if req is None:
            raise ValueError(f"Research request {request_id} not found")

        cls.update_status(request_id, "running")
        try:
            state = run_research_workflow(req.topic, req.depth)
            report_dict = generate_report(req.topic, state.get("notes", []))
            report = cls.save_report(request_id, req.topic, report_dict)
            cls.update_status(request_id, "completed")
            return report
        except Exception as exc:
            logger.exception("Research workflow failed for request %s", request_id)
            cls.update_status(request_id, "failed", error_message=str(exc))
            raise
