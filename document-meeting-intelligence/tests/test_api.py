from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_health():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_list_documents_empty_by_default():
    response = client.get("/documents")
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_knowledge_base_stats_shape():
    response = client.get("/knowledge-base/stats")
    assert response.status_code == 200
    body = response.json()
    assert "total_documents" in body
    assert "total_chunks" in body
    assert "companies" in body
