"""FastAPI dependency providers."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.agent import ChatAgent, create_agent_runner
from app.config import Settings, get_settings


@lru_cache
def get_agent_runner() -> ChatAgent:
    """Return a shared agent runner factory instance.

    The runner itself creates request-scoped tool trackers; it does not store
    unbounded conversation history.
    """
    settings = get_settings()
    return create_agent_runner(settings)


def get_chat_agent(
    agent: Annotated[ChatAgent, Depends(get_agent_runner)],
) -> ChatAgent:
    """Dependency that yields the chat agent (overridable in tests)."""
    return agent


SettingsDep = Annotated[Settings, Depends(get_settings)]
ChatAgentDep = Annotated[ChatAgent, Depends(get_chat_agent)]
