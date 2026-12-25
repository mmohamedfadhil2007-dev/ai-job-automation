from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.models import Application, Job
from app.core.ollama_client import ollama_client
from app.core.schemas import (
    AnalyzeJobsRequest,
    AnalyzeJobsResponse,
    PrepareApplicationsRequest,
    PrepareApplicationsResponse,
    AnalyzeAndPrepareRequest,
    AnalyzeAndPrepareResponse,
    AnswerFieldRequest,
    AnswerFieldResponse,
    ApplicationPackageDTO,
)

from app.modules.agent2_3_ai.service import (
    analyze_jobs,
    prepare_applications,
    analyze_and_prepare,
    answer_application_field,
)


router = APIRouter(
    prefix="/api/ai",
    tags=["Agents 2 & 3 - Analysis & Prep"],
)


def model_name_matches(configured_model: str, available_model: str) -> bool:
    """Treat an omitted tag and ``:latest`` as equivalent only."""
    if configured_model == available_model:
        return True

    def without_latest_tag(model_name: str) -> str:
        return (
            model_name[:-len(":latest")]
            if model_name.endswith(":latest")
            else model_name
        )

    configured_base = without_latest_tag(configured_model)
    available_base = without_latest_tag(available_model)
    return (
        configured_base == available_base
        and (":" not in configured_model or configured_model.endswith(":latest"))
        and (":" not in available_model or available_model.endswith(":latest"))
    )


@router.get("/health")
def health_check():
    try:
        models = ollama_client.list_models()

        chat_available = any(
            model_name_matches(settings.LLM_MODEL, model)
            for model in models
        )
        embed_available = any(
            model_name_matches(settings.EMBED_MODEL, model)
            for model in models
        )

        return {
            "status": "ok" if chat_available and embed_available else "degraded",
            "ollama": "connected",
            "models": models,
            "chat_model_available": chat_available,
            "embedding_model_available": embed_available,
        }

    except Exception as exc:
        return {
            "status": "degraded",
            "ollama": "unavailable",
            "error": str(exc)[:200],
        }


@router.post("/analyze", response_model=AnalyzeJobsResponse)
def analyze_endpoint(
    request: AnalyzeJobsRequest,
    db: Session = Depends(get_db),
):
    try:
        return analyze_jobs(
            db=db,
            profile_id=request.profile_id,
            job_ids=request.job_ids,
            min_match_score=request.min_match_score,
            auto_refine_if_low=request.auto_refine_if_low,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/prepare", response_model=PrepareApplicationsResponse)
def prepare_endpoint(
    request: PrepareApplicationsRequest,
    db: Session = Depends(get_db),
):
    try:
        return prepare_applications(
            db=db,
            profile_id=request.profile_id,
            job_ids=request.job_ids,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post(
    "/analyze-and-prepare",
    response_model=AnalyzeAndPrepareResponse,
)
def analyze_and_prepare_endpoint(
    request: AnalyzeAndPrepareRequest,
    db: Session = Depends(get_db),
):
    try:
        return analyze_and_prepare(
            db=db,
            profile_id=request.profile_id,
            job_ids=request.job_ids,
            min_match_score=request.min_match_score,
            max_to_prepare=request.max_to_prepare,
            auto_refine_if_low=request.auto_refine_if_low,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/answer-field", response_model=AnswerFieldResponse)
def answer_field_endpoint(
    request: AnswerFieldRequest,
    db: Session = Depends(get_db),
):
    try:
        return answer_application_field(
            db=db,
            profile_id=request.profile_id,
            job_id=request.job_id,
            question=request.question,
            field_type=request.field_type,
            options=request.options,
            max_chars=request.max_chars,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get(
    "/applications/{job_id}/preview",
    response_model=ApplicationPackageDTO,
)
def preview_application(
    job_id: str,
    db: Session = Depends(get_db),
):
    application = (
        db.query(Application)
        .filter(Application.job_id == job_id)
        .first()
    )

    if not application:
        raise HTTPException(
            status_code=404,
            detail="Application package not found.",
        )

    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")

    return {
        "application_id": application.id,
        "job_id": application.job_id,
        "profile_id": application.profile_id,
        "apply_url": job.apply_url,
        "apply_type": job.apply_type,
        "tailored_summary": application.tailored_summary,
        "tailored_bullets": application.tailored_bullets or [],
        "cover_note": application.cover_note,
        "answers": application.answers or {},
        "tailored_resume_path": application.tailored_resume_path,
        "user_approved": False,
        "status": application.status,
    }
