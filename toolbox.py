"""
services/toolbox.py
====================
Implements the tool belt available to the research agent:

    * WebSearchTool     - DuckDuckGo HTML search (no API key required)
    * CalculatorTool    - safe arithmetic evaluation
    * WikipediaTool     - Wikipedia summary lookup
    * PDFTool           - extract text from a PDF (local path or URL)
    * SummarizationTool - LLM-backed text summarization
    * TranslationTool   - LLM-backed text translation

Each tool is exposed as a LangChain `StructuredTool` so it can be bound
to a tool-calling agent / LangGraph node via `.bind_tools()`.
"""

from __future__ import annotations

import ast
import io
import logging
import operator
from typing import List

import httpx
from bs4 import BeautifulSoup
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from config import get_settings

logger = logging.getLogger(__name__)

USER_AGENT = "AIResearchAssistant/1.0 (+https://github.com/example/ai-research-assistant)"


# ---------------------------------------------------------------------------
# Web Search Tool
# ---------------------------------------------------------------------------

class WebSearchInput(BaseModel):
    query: str = Field(..., description="The search query")
    max_results: int = Field(5, description="Maximum number of results to return", ge=1, le=10)


def _web_search(query: str, max_results: int = 5) -> str:
    """Search the web via DuckDuckGo's HTML endpoint (no API key needed)."""
    settings = get_settings()

    if settings.serpapi_api_key:
        try:
            return _serpapi_search(query, max_results, settings.serpapi_api_key)
        except Exception as exc:  # pragma: no cover - network dependent
            logger.warning("SerpAPI search failed, falling back to DuckDuckGo: %s", exc)

    try:
        resp = httpx.post(
            "https://html.duckduckgo.com/html/",
            data={"q": query},
            headers={"User-Agent": USER_AGENT},
            timeout=15.0,
        )
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        return f"Web search failed: {exc}"

    soup = BeautifulSoup(resp.text, "html.parser")
    results = []
    for result in soup.select(".result")[:max_results]:
        title_el = result.select_one(".result__a")
        snippet_el = result.select_one(".result__snippet")
        if not title_el:
            continue
        title = title_el.get_text(strip=True)
        url = title_el.get("href", "")
        snippet = snippet_el.get_text(strip=True) if snippet_el else ""
        results.append(f"- {title}\n  URL: {url}\n  {snippet}")

    if not results:
        return f"No web results found for query: {query!r}"

    return "\n".join(results)


def _serpapi_search(query: str, max_results: int, api_key: str) -> str:  # pragma: no cover
    resp = httpx.get(
        "https://serpapi.com/search.json",
        params={"q": query, "api_key": api_key, "num": max_results},
        timeout=15.0,
    )
    resp.raise_for_status()
    data = resp.json()
    lines = []
    for item in data.get("organic_results", [])[:max_results]:
        lines.append(
            f"- {item.get('title')}\n  URL: {item.get('link')}\n  {item.get('snippet', '')}"
        )
    return "\n".join(lines) if lines else f"No web results found for query: {query!r}"


web_search_tool = StructuredTool.from_function(
    func=_web_search,
    name="web_search",
    description=(
        "Search the public web for up-to-date information. Use this for "
        "current events, recent data, or anything that may not be in your "
        "training data. Input: a search query string."
    ),
    args_schema=WebSearchInput,
)


# ---------------------------------------------------------------------------
# Calculator Tool
# ---------------------------------------------------------------------------

class CalculatorInput(BaseModel):
    expression: str = Field(..., description="A mathematical expression, e.g. '(2 + 3) * 4 / 2'")


_ALLOWED_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.FloorDiv: operator.floordiv,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _safe_eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError("Only numeric constants are allowed")
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_OPERATORS:
        return _ALLOWED_OPERATORS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_OPERATORS:
        return _ALLOWED_OPERATORS[type(node.op)](_safe_eval(node.operand))
    raise ValueError(f"Unsupported expression: {ast.dump(node)}")


def _calculator(expression: str) -> str:
    """Safely evaluate an arithmetic expression without using eval()."""
    try:
        tree = ast.parse(expression, mode="eval")
        result = _safe_eval(tree)
        return str(result)
    except Exception as exc:
        return f"Could not evaluate expression {expression!r}: {exc}"


calculator_tool = StructuredTool.from_function(
    func=_calculator,
    name="calculator",
    description=(
        "Evaluate a mathematical expression (supports +, -, *, /, //, %, ** "
        "and parentheses). Input: an arithmetic expression string."
    ),
    args_schema=CalculatorInput,
)


# ---------------------------------------------------------------------------
# Wikipedia Tool
# ---------------------------------------------------------------------------

class WikipediaInput(BaseModel):
    query: str = Field(..., description="Topic or page title to look up on Wikipedia")


def _wikipedia_lookup(query: str) -> str:
    try:
        search_resp = httpx.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "format": "json",
                "srlimit": 1,
            },
            headers={"User-Agent": USER_AGENT},
            timeout=15.0,
        )
        search_resp.raise_for_status()
        search_results = search_resp.json().get("query", {}).get("search", [])
        if not search_results:
            return f"No Wikipedia article found for {query!r}"

        title = search_results[0]["title"]
        summary_resp = httpx.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}",
            headers={"User-Agent": USER_AGENT},
            timeout=15.0,
        )
        summary_resp.raise_for_status()
        data = summary_resp.json()
        extract = data.get("extract", "No summary available.")
        page_url = data.get("content_urls", {}).get("desktop", {}).get("page", "")
        return f"Title: {title}\nURL: {page_url}\nSummary: {extract}"
    except httpx.HTTPError as exc:
        return f"Wikipedia lookup failed: {exc}"


wikipedia_tool = StructuredTool.from_function(
    func=_wikipedia_lookup,
    name="wikipedia_lookup",
    description=(
        "Look up a topic on Wikipedia and return its summary and URL. "
        "Useful for background/encyclopedic knowledge. Input: a topic or "
        "page title."
    ),
    args_schema=WikipediaInput,
)


# ---------------------------------------------------------------------------
# PDF Tool
# ---------------------------------------------------------------------------

class PDFInput(BaseModel):
    source: str = Field(..., description="A local file path or a URL pointing to a PDF file")
    max_chars: int = Field(6000, description="Maximum number of characters of text to return")


def _read_pdf(source: str, max_chars: int = 6000) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:  # pragma: no cover
        return "pypdf is not installed. Add it to requirements.txt."

    try:
        if source.startswith("http://") or source.startswith("https://"):
            resp = httpx.get(source, headers={"User-Agent": USER_AGENT}, timeout=30.0)
            resp.raise_for_status()
            reader = PdfReader(io.BytesIO(resp.content))
        else:
            reader = PdfReader(source)

        text_parts: List[str] = []
        for page in reader.pages:
            text_parts.append(page.extract_text() or "")
            if sum(len(p) for p in text_parts) >= max_chars:
                break

        full_text = "\n".join(text_parts).strip()
        if not full_text:
            return "No extractable text found in this PDF (it may be scanned/image-based)."
        return full_text[:max_chars]
    except Exception as exc:
        return f"Could not read PDF from {source!r}: {exc}"


pdf_tool = StructuredTool.from_function(
    func=_read_pdf,
    name="read_pdf",
    description=(
        "Extract text content from a PDF file given a local file path or a "
        "URL. Use this when a source document is a PDF."
    ),
    args_schema=PDFInput,
)


# ---------------------------------------------------------------------------
# Summarization Tool  (LLM backed - lazily bound to avoid circular imports)
# ---------------------------------------------------------------------------

class SummarizationInput(BaseModel):
    text: str = Field(..., description="The text to summarize")
    target_length: str = Field(
        "a short paragraph", description="Desired summary length, e.g. 'three bullet points'"
    )


def _make_summarization_tool() -> StructuredTool:
    def _summarize(text: str, target_length: str = "a short paragraph") -> str:
        from services.prompt_templates import SUMMARIZATION_PROMPT
        from services.agent import get_chat_model

        llm = get_chat_model()
        chain = SUMMARIZATION_PROMPT | llm
        result = chain.invoke({"text": text, "target_length": target_length})
        return result.content if hasattr(result, "content") else str(result)

    return StructuredTool.from_function(
        func=_summarize,
        name="summarize_text",
        description="Summarize a block of text to a target length using the LLM.",
        args_schema=SummarizationInput,
    )


# ---------------------------------------------------------------------------
# Translation Tool (LLM backed)
# ---------------------------------------------------------------------------

class TranslationInput(BaseModel):
    text: str = Field(..., description="The text to translate")
    target_language: str = Field(..., description="Target language, e.g. 'French', 'Japanese'")


def _make_translation_tool() -> StructuredTool:
    def _translate(text: str, target_language: str) -> str:
        from services.prompt_templates import TRANSLATION_PROMPT
        from services.agent import get_chat_model

        llm = get_chat_model()
        chain = TRANSLATION_PROMPT | llm
        result = chain.invoke({"text": text, "target_language": target_language})
        return result.content if hasattr(result, "content") else str(result)

    return StructuredTool.from_function(
        func=_translate,
        name="translate_text",
        description="Translate text into a target language using the LLM.",
        args_schema=TranslationInput,
    )


def get_all_tools() -> List[StructuredTool]:
    """Return the full tool belt bound for use by an agent."""
    return [
        web_search_tool,
        calculator_tool,
        wikipedia_tool,
        pdf_tool,
        _make_summarization_tool(),
        _make_translation_tool(),
    ]
