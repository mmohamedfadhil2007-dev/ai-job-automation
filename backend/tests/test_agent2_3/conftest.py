import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base
from app.core.models import UserProfile, Job


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    Session = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    session = Session()

    profile = UserProfile(
        id="default_user",
        full_name="Test Candidate",
        email="test@example.com",
        location="Chennai",
        target_role="Python Developer",
        years_experience=1,
        skills=["Python", "FastAPI", "SQL"],
        resume_text="Python developer with FastAPI and SQL experience.",
        default_answers={
            "notice_period": "Immediate",
        },
    )

    job = Job(
        id="test_job",
        source="test",
        url_hash="test_hash",
        title="Python Developer",
        company="Test Company",
        location="Remote",
        work_mode="remote",
        apply_url="https://example.com/apply",
        apply_type="mock",
        jd_text="Python FastAPI SQL developer required. " * 5,
        screening_questions=[],
        status="FOUND",
    )

    session.add(profile)
    session.add(job)
    session.commit()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
