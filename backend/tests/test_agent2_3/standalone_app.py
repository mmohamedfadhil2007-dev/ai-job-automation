import hashlib
import json
from pathlib import Path

from fastapi import FastAPI

from app.core.database import Base, engine, SessionLocal
from app.core.models import UserProfile, Job
from app.modules.agent2_3_ai.router import router


app = FastAPI(
    title="Standalone Agents 2 & 3 Test Server",
    version="1.0.0",
)


def seed_database():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:
        profile_path = Path("app/fixtures/sample_profile.json")
        jobs_path = Path("app/fixtures/sample_raw_jobs.json")

        profile_data = json.loads(
            profile_path.read_text(encoding="utf-8")
        )

        jobs_data = json.loads(
            jobs_path.read_text(encoding="utf-8")
        )

        if isinstance(jobs_data, dict):
            jobs_data = jobs_data.get("jobs", [])

        existing_profile = (
            db.query(UserProfile)
            .filter(UserProfile.id == profile_data["id"])
            .first()
        )

        if not existing_profile:
            db.add(UserProfile(**profile_data))

        # Seed jobs only when the jobs table is empty.
        if db.query(Job).count() == 0:
            allowed = {column.name for column in Job.__table__.columns}

            for job in jobs_data:
                job = dict(job)

                apply_url = (job.get("apply_url") or "").strip().lower()

                job["url_hash"] = hashlib.sha256(
                    apply_url.encode("utf-8")
                ).hexdigest()

                filtered = {
                    key: value
                    for key, value in job.items()
                    if key in allowed
                }

                db.add(Job(**filtered))

        db.commit()
        print("SQLite database seeded successfully.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


@app.on_event("startup")
def startup_event():
    seed_database()


app.include_router(router)


@app.get("/")
def root():
    return {
        "message": "Standalone Agents 2 & 3 server is running.",
        "docs": "/docs",
    }
