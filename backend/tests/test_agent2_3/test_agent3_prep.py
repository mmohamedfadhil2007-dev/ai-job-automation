from unittest.mock import patch

from app.core.models import UserProfile, Job
from app.modules.agent2_3_ai.agent3_prep import (
    answer_application_field,
    prepare_single_application,
)
from app.modules.agent2_3_ai.schemas_internal import ApplicationContentOutput


def test_default_answer_skips_ollama(db):
    profile = db.query(UserProfile).first()
    job = db.query(Job).first()

    with patch(
        "app.modules.agent2_3_ai.agent3_prep.ollama_client.chat_structured"
    ) as mocked:

        result = answer_application_field(
            db,
            profile,
            job,
            "What is your notice period?",
        )

    assert result["answer"] == "Immediate"
    assert result["used_default_answer"] is True
    assert result["needs_user_review"] is False
    mocked.assert_not_called()


def test_unknown_answer_uses_ollama(db):
    profile = db.query(UserProfile).first()
    job = db.query(Job).first()

    with patch(
        "app.modules.agent2_3_ai.agent3_prep.ollama_client.chat_structured",
        return_value=(
            '{"answer":"","confidence":"low","needs_user_review":true}',
            {"prompt_tokens": 1, "eval_tokens": 1, "duration_ms": 1},
        ),
    ) as mocked:

        result = answer_application_field(
            db,
            profile,
            job,
            "What is your visa status?",
        )

    assert result["needs_user_review"] is True
    assert result["answer"] == ""
    mocked.assert_called_once()


def test_dropdown_answer_requires_exact_option(db):
    profile = db.query(UserProfile).first()
    job = db.query(Job).first()

    with patch(
        "app.modules.agent2_3_ai.agent3_prep.ollama_client.chat_structured",
        return_value=(
            '{"answer":"Maybe","confidence":"high","needs_user_review":false}',
            {"prompt_tokens": 1, "eval_tokens": 1, "duration_ms": 1},
        ),
    ):

        result = answer_application_field(
            db,
            profile,
            job,
            "Are you available?",
            options=["Yes", "No"],
        )

    assert result["answer"] == ""
    assert result["needs_user_review"] is True


def test_agent3_does_not_overwrite_submitted(db):
    profile = db.query(UserProfile).first()
    job = db.query(Job).first()

    from app.core.models import Application

    job.status = "MATCHED"

    application = Application(
        id="test_application",
        job_id=job.id,
        profile_id=profile.id,
        status="SUBMITTED",
        user_approved=True,
    )

    db.add(application)
    db.commit()

    result = prepare_single_application(db, profile, job)

    assert result["status"] == "SUBMITTED"
    assert application.user_approved is True


def test_agent3_omits_blank_review_needed_screening_answers(db):
    profile = db.query(UserProfile).first()
    job = db.query(Job).first()
    job.status = "MATCHED"
    job.screening_questions = ["Describe a project you built."]
    db.commit()

    content = ApplicationContentOutput(
        tailored_summary="Python developer.",
        tailored_bullets=["Built APIs."],
        cover_note="Hello.",
    )

    with (
        patch(
            "app.modules.agent2_3_ai.agent3_prep.generate_application_content",
            return_value=(
                content,
                {"prompt_tokens": 1, "eval_tokens": 1, "duration_ms": 1},
            ),
        ),
        patch(
            "app.modules.agent2_3_ai.agent3_prep.answer_application_field",
            return_value={
                "answer": "",
                "needs_user_review": True,
                "used_default_answer": False,
            },
        ),
        patch(
            "app.modules.agent2_3_ai.agent3_prep.build_resume_pdf",
            return_value="data/resumes/test_job.pdf",
        ),
    ):
        result = prepare_single_application(db, profile, job)

    assert result["answers"] == {}
