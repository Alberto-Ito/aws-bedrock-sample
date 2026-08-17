"""Health and config endpoint tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_health() -> None:
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "strands-chat-backend",
    }


def test_public_config() -> None:
    client = TestClient(app)
    response = client.get("/api/config")
    assert response.status_code == 200
    payload = response.json()
    assert payload["knowledge_provider"] == "local"
    assert payload["model_provider"] == "bedrock"
    assert "BEDROCK" not in str(payload).upper() or "MODEL" not in payload
    assert "aws" not in payload
