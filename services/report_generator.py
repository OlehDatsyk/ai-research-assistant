"""
services/report_generator.py
=============================
Turns the raw output of the LangGraph research workflow (free-form
synthesis + per-sub-question notes) into a structured report using the
LLM's structured-output mode (`with_structured_output`), then renders
that structure to a polished Markdown document.

Structured output guarantees the response conforms to `StructuredReport`
(schemas.py), which is what lets `routers/reports.py` reliably persist
and re-render the report later (e.g. as HTML or PDF export).
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List

from services.agent import get_chat_model
from services.prompt_templates import REPORT_PROMPT
from schemas import SourceSchema, StructuredReport

logger = logging.getLogger(__name__)

_URL_RE = re.compile(r"https?://[^\s)\]]+")


def _extract_sources_from_notes(notes: List[Dict[str, Any]]) -> List[SourceSchema]:
    """Best-effort extraction of URLs mentioned by tools during research,
    used as a fallback / supplement to LLM-identified sources."""
    seen = set()
    sources: List[SourceSchema] = []
    for note in notes:
        text = note.get("answer", "")
        for url in _URL_RE.findall(text):
            url = url.rstrip(".,)")
            if url in seen:
                continue
            seen.add(url)
            sources.append(
                SourceSchema(title=url, url=url, snippet=note.get("sub_question"))
            )
    return sources


def generate_structured_report(
    topic: str, notes: List[Dict[str, Any]]
) -> StructuredReport:
    """Call the LLM with structured output enabled to produce a
    `StructuredReport`."""
    llm = get_chat_model()
    structured_llm = llm.with_structured_output(StructuredReport)

    research_notes_text = "\n\n".join(
        f"### Sub-question: {n['sub_question']}\n{n['answer']}" for n in notes
    )

    chain = REPORT_PROMPT | structured_llm
    report: StructuredReport = chain.invoke(
        {"topic": topic, "research_notes": research_notes_text}
    )

    # Merge/augment LLM-identified sources with URLs we scraped from the
    # raw tool output, in case the model omitted some.
    extracted = _extract_sources_from_notes(notes)
    existing_urls = {s.url for s in report.sources if s.url}
    for src in extracted:
        if src.url not in existing_urls:
            report.sources.append(src)
            existing_urls.add(src.url)

    return report


def render_markdown(topic: str, report: StructuredReport) -> str:
    """Render a `StructuredReport` into a clean Markdown document matching
    the required report structure: Executive Summary, Key Findings,
    Detailed Analysis, Pros, Cons, Recommendations, Sources."""

    def bullet_list(items: List[str]) -> str:
        if not items:
            return "_None identified._"
        return "\n".join(f"- {item}" for item in items)

    def source_list(sources: List[SourceSchema]) -> str:
        if not sources:
            return "_No sources cited._"
        lines = []
        for s in sources:
            if s.url:
                lines.append(
                    f"- [{s.title}]({s.url})" + (f" - {s.snippet}" if s.snippet else "")
                )
            else:
                lines.append(f"- {s.title}" + (f" - {s.snippet}" if s.snippet else ""))
        return "\n".join(lines)

    md = f"""# Research Report: {topic}

## Executive Summary

{report.executive_summary}

## Key Findings

{bullet_list(report.key_findings)}

## Detailed Analysis

{report.detailed_analysis}

## Pros

{bullet_list(report.pros)}

## Cons

{bullet_list(report.cons)}

## Recommendations

{bullet_list(report.recommendations)}

## Sources

{source_list(report.sources)}
"""
    return md.strip() + "\n"


def generate_report(topic: str, notes: List[Dict[str, Any]]) -> Dict[str, Any]:
    """High level convenience function: structured report + markdown,
    returned as a plain dict ready to persist via the reports router."""
    structured = generate_structured_report(topic, notes)
    markdown = render_markdown(topic, structured)
    return {
        "executive_summary": structured.executive_summary,
        "key_findings": structured.key_findings,
        "detailed_analysis": structured.detailed_analysis,
        "pros": structured.pros,
        "cons": structured.cons,
        "recommendations": structured.recommendations,
        "sources": [json.loads(s.model_dump_json()) for s in structured.sources],
        "markdown": markdown,
    }
