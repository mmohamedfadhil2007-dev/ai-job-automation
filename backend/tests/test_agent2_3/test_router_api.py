from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.config import settings
from app.core.models import AgentRun, Job, UserProfile
from app.modules.agent2_3_ai.agent2_analysis import analyze_single_job
from app.modules.agent2_3_ai.router import router
from app.modules.agent2_3_ai.schemas_internal import JobAnalysisOutput


def test_health_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "LLM_MODEL", "llama3.2:3b")
    monkeypatch.setattr(settings, "EMBED_MODEL", "nomic-embed-text")
    monkeypatch.setattr(
        "app.modules.agent2_3_ai.router.ollama_client.list_models",
        lambda: ["llama3.2:3b", "nomic-embed-text:latest"],
    )

    app = FastAPI()
    app.include_router(router)

    response = TestClient(app).get("/api/ai/health")

    assert response.status_code == 200
    assert response.json()["ollama"] == "connected"
    assert response.json()["status"] == "ok"

    monkeypatch.setattr(
        "app.modules.agent2_3_ai.router.ollama_client.list_models",
        lambda: ["llama3.2:3b", "nomic-embed-text:v1.5"],
    )
    response = TestClient(app).get("/api/ai/health")
    assert response.status_code == 200
    assert response.json()["embedding_model_available"] is False
    assert response.json()["status"] == "degraded"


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


def test_analyze_and_prepare_accepts_submitted_job(db):
    job = db.query(Job).filter(Job.id == "test_job").one()
    job.status = "SUBMITTED"
    db.commit()

    app = FastAPI()
    app.include_router(router)

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    response = TestClient(app).post(
        "/api/ai/analyze-and-prepare",
        json={
            "profile_id": "default_user",
            "job_ids": ["test_job"],
            "auto_refine_if_low": False,
        },
    )

    assert response.status_code == 200
    result = response.json()["analysis"]["results"][0]
    assert result["status"] == "SUBMITTED"
    assert result["title"] == "Python Developer"
    assert result["match_score"] == 0


def test_agent2_success_log_uses_standard_name_and_status(db, monkeypatch):
    profile = db.query(UserProfile).one()
    job = db.query(Job).filter(Job.id == "test_job").one()

    monkeypatch.setattr(
        "app.modules.agent2_3_ai.agent2_analysis.generate_embeddings",
        lambda *_: (0.8, {"prompt_tokens": 2, "duration_ms": 3}),
    )
    monkeypatch.setattr(
        "app.modules.agent2_3_ai.agent2_analysis.analyze_job_with_llm",
        lambda *_: (
            JobAnalysisOutput(
                must_have_skills=["Python"],
                nice_to_have_skills=[],
                rubric_fit=80,
                match_reason="Strong fit.",
            ),
            {"prompt_tokens": 5, "eval_tokens": 7, "duration_ms": 11},
        ),
    )

    analyze_single_job(db, profile, job)
    run = db.query(AgentRun).one()
    assert run.agent_name == "agent2_analysis"
    assert run.status == "SUCCESS"
