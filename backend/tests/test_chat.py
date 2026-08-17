"""Chat endpoint tests with a mocked agent."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.agent import AgentChatResult
from app.dependencies import get_chat_agent
from app.main import app
from app.models import ToolExecution


class FakeAgent:
    def chat(self, message: str, *, session_id: str) -> AgentChatResult:
        return AgentChatResult(
            answer=f"Echo: {message}",
            tool_executions=[
                ToolExecution(
                    tool="kb_search",
                    status="success",
                    summary="Found 2 relevant documents",
                )
            ],
        )


def test_chat_empty_message() -> None:
    client = TestClient(app)
    response = client.post("/api/chat", json={"message": "   "})
    assert response.status_code == 422


def test_chat_missing_message() -> None:
    client = TestClient(app)
    response = client.post("/api/chat", json={})
    assert response.status_code == 422


def test_chat_with_mocked_agent() -> None:
    app.dependency_overrides[get_chat_agent] = lambda: FakeAgent()
    try:
        client = TestClient(app)
        response = client.post(
            "/api/chat",
            json={"message": "What is the price of product ABC-123?"},
        )
        assert response.status_code == 200
        payload = response.json()
        assert "ABC-123" in payload["answer"]
        assert payload["session_id"]
        assert payload["tool_executions"][0]["tool"] == "kb_search"
    finally:
        app.dependency_overrides.clear()


def test_chat_preserves_session_id() -> None:
    app.dependency_overrides[get_chat_agent] = lambda: FakeAgent()
    try:
        client = TestClient(app)
        response = client.post(
            "/api/chat",
            json={"message": "Hello", "session_id": "session-fixed-1"},
        )
        assert response.status_code == 200
        assert response.json()["session_id"] == "session-fixed-1"
    finally:
        app.dependency_overrides.clear()
