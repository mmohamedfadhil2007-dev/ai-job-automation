import httpx

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.models import Job, UserProfile
from app.core.schemas import RefineSearchRequest

from app.modules.agent2_3_ai.agent2_analysis import analyze_single_job
from app.modules.agent2_3_ai.agent3_prep import (
    prepare_single_application,
    answer_application_field as agent3_answer_application_field,
)
from app.core.ollama_client import ollama_client


class RefineKeywordsOutput(BaseModel):
    suggested_keywords: list[str] = Field(default_factory=list)


def get_profile(db: Session, profile_id: str) -> UserProfile:
    profile = (
        db.query(UserProfile)
        .filter(UserProfile.id == profile_id)
        .first()
    )

    if not profile:
        raise ValueError(f"Profile '{profile_id}' not found.")

    return profile


def get_jobs(
    db: Session,
    job_ids: list[str] | None = None,
    status: str | None = None,
) -> list[Job]:

    query = db.query(Job)

    if job_ids:
        query = query.filter(Job.id.in_(job_ids))
    elif status:
        query = query.filter(Job.status == status)

    return query.all()


def generate_refinement_keywords(
    profile: UserProfile,
    reason: str,
) -> list[str]:

    messages = [
        {
            "role": "system",
            "content": "Suggest 2 to 4 concise alternative job-search keywords.",
        },
        {
            "role": "user",
            "content": (
                f"Role: {profile.target_role}\n"
                f"Skills: {profile.skills}\n"
                f"Reason: {reason}"
            ),
        },
    ]

    content, _ = ollama_client.chat_structured(
        messages=messages,
        schema=RefineKeywordsOutput,
        model=settings.LLM_MODEL,
        num_ctx=settings.OLLAMA_NUM_CTX,
        temperature=0.0,
    )

    result = RefineKeywordsOutput.model_validate_json(content)
    return result.suggested_keywords[:4]


def trigger_search_refinement(
    profile: UserProfile,
    exclude_job_ids: list[str],
    reason: str,
) -> bool:

    try:
        keywords = generate_refinement_keywords(profile, reason)

        request_data = RefineSearchRequest(
            original_role=profile.target_role or "",
            suggested_keywords=keywords,
            exclude_job_ids=exclude_job_ids,
            reason=reason,
            max_results=10,
        )

        response = httpx.post(
            f"{settings.INTERNAL_API_BASE_URL}/api/search/refine",
            json=request_data.model_dump(),
            timeout=15.0,
        )

        response.raise_for_status()
        return True

    except Exception:
        return False


def analyze_jobs(
    db: Session,
    profile_id: str = "default_user",
    job_ids: list[str] | None = None,
    min_match_score: int | None = None,
    auto_refine_if_low: bool = True,
) -> dict:

    profile = get_profile(db, profile_id)

    threshold = (
        min_match_score
        if min_match_score is not None
        else settings.MATCH_THRESHOLD
    )

    jobs = get_jobs(
        db,
        job_ids=job_ids,
        status="FOUND" if not job_ids else None,
    )

    results = []

    for job in jobs:
        result = analyze_single_job(db, profile, job)

        if (
            result.get("status") == "MATCHED"
            and result.get("match_score", 0) < threshold
        ):
            job.status = "REJECTED"
            db.commit()
            result["status"] = "REJECTED"

        results.append(result)

    matched_count = sum(
        result.get("status") == "MATCHED" for result in results
    )
    rejected_count = sum(
        result.get("status") == "REJECTED" for result in results
    )
    failed_count = sum(
        result.get("status") == "FAILED" for result in results
    )

    refined_triggered = False

    if (
        auto_refine_if_low
        and matched_count < settings.MIN_MATCHES_BEFORE_REFINE
    ):
        refined_triggered = trigger_search_refinement(
            profile,
            [job.id for job in jobs],
            f"Only {matched_count} matching jobs were found.",
        )

    return {
        "total_jobs": len(jobs),
        "analyzed_count": len(jobs),
        "matched_count": matched_count,
        "rejected_count": rejected_count,
        "failed_count": failed_count,
        "refined_triggered": refined_triggered,
        "results": results,
    }


def prepare_applications(
    db: Session,
    profile_id: str = "default_user",
    job_ids: list[str] | None = None,
) -> dict:

    profile = get_profile(db, profile_id)

    if not job_ids:
        return {
            "prepared_count": 0,
            "failed_count": 0,
            "packages": [],
            "errors": [],
        }

    jobs = get_jobs(db, job_ids=job_ids)
    found_ids = {job.id for job in jobs}

    packages = []
    errors = []

    for missing_id in set(job_ids) - found_ids:
        errors.append({
            "job_id": missing_id,
            "error": "Job not found.",
        })

    for job in jobs:
        result = prepare_single_application(db, profile, job)

        if result.get("status") == "PENDING_APPROVAL":
            packages.append(result)
        elif result.get("status") == "FAILED":
            errors.append({
                "job_id": job.id,
                "error": result.get("error", "Preparation failed."),
            })
        else:
            errors.append({
                "job_id": job.id,
                "error": result.get("error", "Job could not be prepared."),
            })

    return {
        "prepared_count": len(packages),
        "failed_count": len(errors),
        "packages": packages,
        "errors": errors,
    }


def analyze_and_prepare(
    db: Session,
    profile_id: str = "default_user",
    job_ids: list[str] | None = None,
    min_match_score: int | None = None,
    max_to_prepare: int = 10,
    auto_refine_if_low: bool = True,
) -> dict:

    analysis = analyze_jobs(
        db,
        profile_id,
        job_ids,
        min_match_score,
        auto_refine_if_low,
    )

    matched_ids = [
        result["job_id"]
        for result in analysis["results"]
        if result.get("status") == "MATCHED"
    ]

    preparation = prepare_applications(
        db,
        profile_id,
        matched_ids[:max(0, max_to_prepare)],
    )

    return {
        "analysis": analysis,
        "preparation": preparation,
    }


def answer_application_field(
    db: Session,
    profile_id: str,
    job_id: str,
    question: str,
    field_type: str = "text",
    options: list[str] | None = None,
    max_chars: int | None = None,
) -> dict:

    profile = get_profile(db, profile_id)
    job = db.query(Job).filter(Job.id == job_id).first()

    if not job:
        raise ValueError(f"Job '{job_id}' not found.")

    return answer_application_field_impl(
        db,
        profile,
        job,
        question,
        field_type,
        options,
        max_chars,
    )


def answer_application_field_impl(
    db,
    profile,
    job,
    question,
    field_type,
    options,
    max_chars,
):
    return agent3_answer_application_field(
        db=db,
        profile=profile,
        job=job,
        question=question,
        field_type=field_type,
        options=options,
        max_chars=max_chars,
    )
