"""tests/test_report_generator.py - tests for Markdown rendering logic
(structured-output LLM calls are not exercised here; see docs/ for
notes on integration-testing the LLM-backed paths with a live API key)."""

from __future__ import annotations

from schemas import SourceSchema, StructuredReport
from services.report_generator import render_markdown, _extract_sources_from_notes


def test_render_markdown_includes_all_sections():
    report = StructuredReport(
        executive_summary="A brief summary.",
        key_findings=["Finding one", "Finding two"],
        detailed_analysis="Paragraph one.\n\nParagraph two.",
        pros=["Pro one"],
        cons=["Con one"],
        recommendations=["Recommendation one"],
        sources=[SourceSchema(title="Example Source", url="https://example.com")],
    )

    md = render_markdown("Test Topic", report)

    assert "# Research Report: Test Topic" in md
    assert "## Executive Summary" in md
    assert "## Key Findings" in md
    assert "- Finding one" in md
    assert "## Detailed Analysis" in md
    assert "## Pros" in md
    assert "## Cons" in md
    assert "## Recommendations" in md
    assert "## Sources" in md
    assert "[Example Source](https://example.com)" in md


def test_render_markdown_handles_empty_lists():
    report = StructuredReport(
        executive_summary="Summary",
        key_findings=[],
        detailed_analysis="Analysis",
        pros=[],
        cons=[],
        recommendations=[],
        sources=[],
    )
    md = render_markdown("Empty Topic", report)
    assert "_None identified._" in md
    assert "_No sources cited._" in md


def test_extract_sources_from_notes_finds_urls():
    notes = [{"sub_question": "Q1", "answer": "See https://example.com/article for details."}]
    sources = _extract_sources_from_notes(notes)
    assert len(sources) == 1
    assert sources[0].url == "https://example.com/article"


def test_extract_sources_from_notes_deduplicates():
    notes = [
        {"sub_question": "Q1", "answer": "https://example.com/a and https://example.com/a again"},
    ]
    sources = _extract_sources_from_notes(notes)
    assert len(sources) == 1
