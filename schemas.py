"""
schemas.py
==========
Pydantic schemas used at the HTTP API boundary (request bodies and
response models). Kept separate from `models.py` (internal persistence
models) so the API contract can evolve independently of storage.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Chat
# ---------------------------------------------------------------------------

class ChatMessageSchema(BaseModel):
    role: str = Field(..., description="One of: user, assistant, system, tool")
    content: str
    created_at: Optional[str] = None


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="The user's chat message")
    conversation_id: Optional[str] = Field(
        None, description="Existing conversation id. Omit to start a new conversation."
    )
    stream: bool = Field(False, description="Whether to stream the response as SSE")


class ChatResponse(BaseModel):
    conversation_id: str
    message: ChatMessageSchema
    tool_calls: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Conversations / Memory
# ---------------------------------------------------------------------------

class ConversationSchema(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int = 0


class ConversationDetailSchema(ConversationSchema):
    messages: List[ChatMessageSchema] = Field(default_factory=list)


class ConversationSearchResult(BaseModel):
    conversation_id: str
    title: str
    snippet: str
    matched_role: str
    created_at: str


# ---------------------------------------------------------------------------
# Research
# ---------------------------------------------------------------------------

class ResearchDepth(BaseModel):
    """Not used directly as a field type, kept for documentation purposes."""
    value: str


class ResearchRequestCreate(BaseModel):
    topic: str = Field(..., min_length=3, description="Topic to research")
    depth: str = Field(
        "standard", pattern="^(quick|standard|deep)$",
        description="quick | standard | deep - controls tool iterations & report length",
    )
    conversation_id: Optional[str] = None


class ResearchStatusSchema(BaseModel):
    id: str
    topic: str
    status: str
    depth: str
    error_message: Optional[str] = None
    created_at: str
    updated_at: str


class ResearchResultSchema(ResearchStatusSchema):
    report: Optional["ReportSchema"] = None


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class SourceSchema(BaseModel):
    title: str
    url: Optional[str] = None
    snippet: Optional[str] = None


class ReportSchema(BaseModel):
    id: str
    research_request_id: str
    topic: str
    executive_summary: str
    key_findings: List[str]
    detailed_analysis: str
    pros: List[str]
    cons: List[str]
    recommendations: List[str]
    sources: List[SourceSchema]
    markdown: str
    created_at: str


class ReportListItemSchema(BaseModel):
    id: str
    topic: str
    created_at: str
    executive_summary: str


# Structured-output schema used when prompting the LLM (see
# services/report_generator.py). Mirrors ReportSchema minus DB metadata.
class StructuredReport(BaseModel):
    executive_summary: str = Field(..., description="2-4 sentence high level summary")
    key_findings: List[str] = Field(..., description="Bullet point list of key findings")
    detailed_analysis: str = Field(..., description="In-depth multi-paragraph analysis")
    pros: List[str] = Field(default_factory=list, description="Advantages / positive aspects")
    cons: List[str] = Field(default_factory=list, description="Disadvantages / risks / limitations")
    recommendations: List[str] = Field(default_factory=list, description="Actionable recommendations")
    sources: List[SourceSchema] = Field(default_factory=list, description="Cited sources")


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    environment: str
    openai_configured: bool


ResearchResultSchema.model_rebuild()
