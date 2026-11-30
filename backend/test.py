"""Smoke tests — run with:  python -m pytest backend/tests -q  (or directly)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "healthy"
    assert data["mode"] in {"demo", "live"}
    assert data["documents"] >= 1


def test_chat_diabetes():
    r = client.post("/api/chat", json={"message": "What are the symptoms of diabetes?"})
    assert r.status_code == 200
    data = r.json()
    assert len(data["answer"]) > 50
    assert data["sources"], "expected at least one source"


def test_chat_fever():
    r = client.post("/api/chat", json={"message": "What should I do if my child has a fever?"})
    assert r.status_code == 200
    assert len(r.json()["answer"]) > 50


def test_chat_greeting():
    r = client.post("/api/chat", json={"message": "hello"})
    assert r.status_code == 200
    assert "Healthcare" in r.json()["answer"]


def test_documents_and_suggestions():
    assert client.get("/api/documents").status_code == 200
    assert len(client.get("/api/suggestions").json()["suggestions"]) >= 5
    assert client.get("/api/knowledge").status_code == 200
    assert client.get("/api/stats").status_code == 200


def test_search():
    r = client.get("/api/search", params={"q": "hypertension"})
    assert r.status_code == 200
    assert r.json()["results"]


if __name__ == "__main__":
    for name, fn in sorted({k: v for k, v in globals().items() if k.startswith("test_")}.items()):
        fn()
        print(f"✅ {name}")
    print("\nAll smoke tests passed.")
