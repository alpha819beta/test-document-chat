"""API-level tests that don't require Qdrant or an API key to be running.

Health degrades gracefully when the vector store is unreachable, so these
assert on structure/behavior rather than a live backend.
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root():
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["service"] == "chat-with-your-docs"


def test_health_shape():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] in ("ok", "degraded")
    assert body["qdrant"] in ("up", "down")
    assert "llm_model" in body
    assert "embedding_model" in body
    assert isinstance(body["anthropic_configured"], bool)


def test_upload_rejects_unsupported_type():
    resp = client.post(
        "/api/documents",
        files={"file": ("bad.zip", b"PK\x03\x04", "application/zip")},
    )
    assert resp.status_code == 415


def test_chat_validation_rejects_empty_message():
    resp = client.post("/api/chat", json={"message": "", "history": []})
    assert resp.status_code == 422
