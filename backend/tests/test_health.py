from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_check_returns_200():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["models_ready"] is True
    assert "versions" in data
    assert "embedding_model" in data["versions"]
    assert "reranker_model" in data["versions"]


def test_root_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    assert "service" in response.json()
