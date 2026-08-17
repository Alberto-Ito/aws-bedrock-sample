"""Shared pytest fixtures. Environment is set before app imports."""

from __future__ import annotations

import os

import pytest

# Must be set before importing application modules that call get_settings().
os.environ.setdefault("BEDROCK_MODEL_ID", "test-model-id")
os.environ.setdefault("KNOWLEDGE_PROVIDER", "local")
os.environ.setdefault("AWS_REGION", "us-east-1")
os.environ.setdefault("ALLOWED_ORIGINS", "http://localhost:5173")
os.environ.setdefault("LOG_LEVEL", "WARNING")
os.environ.setdefault("EXTERNAL_API_BASE_URL", "")


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> None:
    from app.config import clear_settings_cache
    from app.dependencies import get_agent_runner

    clear_settings_cache()
    get_agent_runner.cache_clear()
    yield
    clear_settings_cache()
    get_agent_runner.cache_clear()
