from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.modules.agent2_3_ai.router import router


def test_health_endpoint(monkeypatch):
    monkeypatch.setattr(
        "app.modules.agent2_3_ai.router.ollama_client.list_models",
        lambda: ["llama3.2:3b", "nomic-embed-text"],
    )

    app = FastAPI()
    app.include_router(router)

    response = TestClient(app).get("/api/ai/health")

    assert response.status_code == 200
    assert response.json()["ollama"] == "connected"


def test_answer_field_endpoint_uses_default(db):
    app = FastAPI()
    app.include_router(router)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db

    response = TestClient(app).post(
        "/api/ai/answer-field",
        json={
            "profile_id": "default_user",
            "job_id": "test_job",
            "question": "What is your notice period?",
            "field_type": "text",
        },
    )

    assert response.status_code == 200
    assert response.json()["answer"] == "Immediate"
    assert response.json()["used_default_answer"] is True
