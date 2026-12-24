from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.models import Application, Job, UserProfile
from app.core.ollama_client import log_agent_run
from app.modules.agent4_apply.service import seed_demo_data, submit_application

router = APIRouter(prefix="/api/apply", tags=["Agent 4 - Application Handler"])


class SubmitRequest(BaseModel):
    headless: bool = False


class SubmitResponse(BaseModel):
    job_id: str
    status: str
    apply_type: str
    submission_result: str
    screenshot_path: str | None = None
    draft_path: str | None = None
    callback_warnings: list[str] = []


class ApplicationRowDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    job_id: str
    profile_id: str
    cover_note: str | None = None
    tailored_summary: str | None = None
    tailored_bullets: list[str]
    answers: dict[str, str]
    tailored_resume_path: str | None = None
    user_approved: bool
    status: str
    submission_result: str | None = None
    screenshot_path: str | None = None
    updated_at: datetime


@router.get("/applications", response_model=list[ApplicationRowDTO])
def list_applications(db: Session = Depends(get_db)):
    stmt = select(Application).order_by(Application.updated_at.desc())
    return list(db.scalars(stmt).all())


@router.post("/seed-demo")
def seed_demo(db: Session = Depends(get_db)) -> dict[str, Any]:
    res = seed_demo_data(db)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error", "Failed to seed demo"))
    return res


@router.post("/{job_id}/approve")
def approve_application(job_id: str, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    app_row = db.scalar(select(Application).where(Application.job_id == job_id))
    if app_row is None:
        raise HTTPException(status_code=404, detail=f"No prepared application found for job '{job_id}'")
    if app_row.status == "SUBMITTED":
        raise HTTPException(status_code=409, detail="Application is already SUBMITTED")

    app_row.user_approved = True
    app_row.status = "APPROVED"
    job.status = "APPROVED"
    db.commit()

    log_agent_run(
        db,
        agent_name="agent4_apply",
        action="approve",
        status="SUCCESS",
        job_id=job_id,
    )
    return {"job_id": job_id, "application_id": app_row.id, "user_approved": True, "status": "APPROVED"}


@router.post("/{job_id}/skip")
def skip_application(job_id: str, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    app_row = db.scalar(select(Application).where(Application.job_id == job_id))
    if app_row is not None and app_row.status == "SUBMITTED":
        raise HTTPException(status_code=409, detail="Cannot skip an already SUBMITTED application")

    if app_row is not None:
        app_row.user_approved = False
        app_row.status = "SKIPPED"
    job.status = "SKIPPED"
    db.commit()

    log_agent_run(
        db,
        agent_name="agent4_apply",
        action="skip",
        status="SUCCESS",
        job_id=job_id,
    )
    return {"job_id": job_id, "status": "SKIPPED"}


@router.post("/{job_id}/submit", response_model=SubmitResponse)
def submit_job_application(
    job_id: str,
    payload: SubmitRequest = SubmitRequest(),
    db: Session = Depends(get_db),
):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found")
    app_row = db.scalar(select(Application).where(Application.job_id == job_id))
    if app_row is None:
        raise HTTPException(status_code=404, detail=f"No prepared application found for job '{job_id}'")
    if app_row.status == "SUBMITTED":
        raise HTTPException(status_code=409, detail="Application is already SUBMITTED")
    if not app_row.user_approved:
        raise HTTPException(
            status_code=400,
            detail="Explicit user approval required before submission. Call /approve first.",
        )

    profile = db.get(UserProfile, app_row.profile_id)
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Profile '{app_row.profile_id}' not found")

    return submit_application(db, job, profile, app_row, headless=payload.headless)
