from pathlib import Path

from app.core.models import UserProfile
from app.modules.agent2_3_ai.schemas_internal import ApplicationContentOutput
from app.modules.agent2_3_ai.pdf_builder import (
    build_resume_pdf,
    safe_text,
)


def test_safe_text_converts_unicode():
    result = safe_text("Candidate’s résumé — Python • SQL")
    assert result.isascii()


def test_pdf_generation(tmp_path, monkeypatch):
    from app.modules.agent2_3_ai import pdf_builder

    monkeypatch.setattr(
        pdf_builder.settings,
        "RESUMES_OUTPUT_DIR",
        str(tmp_path / "resumes"),
    )

    profile = UserProfile(
        id="test",
        full_name="Test Candidate",
        email="test@example.com",
        target_role="Python Developer",
        skills=["Python", "SQL"],
        resume_text="Python developer.",
    )

    content = ApplicationContentOutput(
        tailored_summary="Python developer with backend experience.",
        tailored_bullets=["Built APIs using FastAPI."],
        cover_note="I am interested in this position.",
        answers={},
    )

    result = build_resume_pdf(profile, content, "mock_001")

    assert result.endswith("mock_001.pdf")
    assert Path(result).exists()
    assert Path(result).stat().st_size > 0
