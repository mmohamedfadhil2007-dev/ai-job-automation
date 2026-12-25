from app.modules.agent2_3_ai.agent2_analysis import (
    cosine_similarity,
    calculate_skill_overlap,
    passes_hard_filter,
)
from app.modules.agent2_3_ai.schemas_internal import JobAnalysisOutput


def test_cosine_similarity_identical_vectors():
    assert cosine_similarity([1, 0], [1, 0]) == 1.0


def test_cosine_similarity_orthogonal_vectors():
    assert cosine_similarity([1, 0], [0, 1]) == 0.0


def test_cosine_similarity_invalid_vectors():
    assert cosine_similarity([], [1, 2]) == 0.0


def test_skill_overlap(db):
    profile = db.query(__import__(
        "app.core.models", fromlist=["UserProfile"]
    ).UserProfile).first()

    analysis = JobAnalysisOutput(
        must_have_skills=["Python", "FastAPI"],
        nice_to_have_skills=["Docker"],
        rubric_fit=80,
        match_reason="Good technical match.",
    )

    score, matched, missing = calculate_skill_overlap(
        profile,
        analysis,
    )

    assert "Python" in matched
    assert "FastAPI" in matched
    assert "Docker" in missing
    assert score > 0


def test_hard_filter_accepts_valid_job(db):
    from app.core.models import Job, UserProfile

    profile = db.query(UserProfile).first()
    job = db.query(Job).first()

    assert passes_hard_filter(job, profile)
