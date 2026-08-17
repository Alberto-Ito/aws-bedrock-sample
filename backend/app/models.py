"""Pydantic request and response models."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    """Incoming chat request body."""

    message: str = Field(..., min_length=1, max_length=8000)
    session_id: str | None = Field(default=None, max_length=128)

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("message must not be empty")
        return stripped

    @field_validator("session_id")
    @classmethod
    def session_id_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None


class ToolExecution(BaseModel):
    """Summary of a single tool invocation for the UI."""

    tool: str
    status: Literal["success", "error", "skipped"] = "success"
    summary: str = ""


class ChatResponse(BaseModel):
    """Chat response returned to the client."""

    answer: str
    session_id: str
    tool_executions: list[ToolExecution] = Field(default_factory=list)


class HealthResponse(BaseModel):
    """Health check payload."""

    status: str = "ok"
    service: str = "strands-chat-backend"


class PublicConfigResponse(BaseModel):
    """Safe public configuration."""

    knowledge_provider: str
    model_provider: str


class KnowledgeResult(BaseModel):
    """Normalized knowledge search hit."""

    text: str
    score: float = 0.0
    source: str = "unknown"


class KnowledgeSearchResponse(BaseModel):
    """Normalized kb_search tool output."""

    query: str
    results: list[KnowledgeResult] = Field(default_factory=list)


class ApiParamsResponse(BaseModel):
    """Normalized get_api_params tool output."""

    valid: bool
    endpoint: str = ""
    method: str = "GET"
    path_params: dict[str, str] = Field(default_factory=dict)
    query_params: dict[str, str] = Field(default_factory=dict)
    missing_params: list[str] = Field(default_factory=list)
    error: str | None = None


class QueryApiResponse(BaseModel):
    """Normalized query_api tool output."""

    success: bool
    status_code: int = 0
    data: dict[str, Any] | None = None
    error: str | None = None


class ValidateAnswerResponse(BaseModel):
    """Normalized validate_answer tool output."""

    valid: bool
    issues: list[str] = Field(default_factory=list)
    validated_answer: str = ""
