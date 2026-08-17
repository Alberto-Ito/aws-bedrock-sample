"""Request-scoped tool execution tracking via contextvars."""

from __future__ import annotations

from contextvars import ContextVar

from app.models import ToolExecution

_tool_executions: ContextVar[list[ToolExecution] | None] = ContextVar(
    "tool_executions",
    default=None,
)


def start_tool_tracking() -> list[ToolExecution]:
    """Begin collecting tool executions for the current request."""
    bucket: list[ToolExecution] = []
    _tool_executions.set(bucket)
    return bucket


def record_tool(tool: str, status: str, summary: str) -> None:
    """Record a tool execution if tracking is active."""
    bucket = _tool_executions.get()
    if bucket is None:
        return
    bucket.append(ToolExecution(tool=tool, status=status, summary=summary))  # type: ignore[arg-type]


def get_tool_executions() -> list[ToolExecution]:
    """Return executions collected for the current request."""
    return list(_tool_executions.get() or [])
