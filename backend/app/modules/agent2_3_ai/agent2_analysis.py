
import math
import re

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.models import Job, UserProfile
from app.core.ollama_client import ollama_client, log_agent_run

from app.modules.agent2_3_ai.schemas_internal import JobAnalysisOutput
from app.modules.agent2_3_ai.prompts import AGENT2_SYSTEM_PROMPT


def clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0

    dot_product = sum(x * y for x, y in zip(a, b))

    magnitude_a = math.sqrt(sum(x * x for x in a))
    magnitude_b = math.sqrt(sum(y * y for y in b))

    if magnitude_a == 0 or magnitude_b == 0:
        return 0.0

    return dot_product / (magnitude_a * magnitude_b)


def passes_hard_filter(job: Job, profile: UserProfile) -> bool:
    jd = clean_text(job.jd_text or "").lower()

    if len(jd) < 50:
        return False

    if not job.title or not job.company:
        return False

    if profile.preferred_locations and job.location:
        preferred = {loc.lower() for loc in profile.preferred_locations}

        if (
            job.location.lower() not in preferred
            and "any" not in preferred
            and "remote" not in preferred
        ):
            if job.work_mode != "remote":
                return False

    return True


def calculate_skill_overlap(
    profile: UserProfile,
    analysis: JobAnalysisOutput,
) -> tuple[float, list[str], list[str]]:

    candidate_skills = {
        skill.strip().lower()
        for skill in (profile.skills or [])
        if skill.strip()
    }

    must_have = analysis.must_have_skills
    nice_to_have = analysis.nice_to_have_skills

    all_required = must_have + nice_to_have

    matched = [
        skill for skill in all_required
        if skill.strip().lower() in candidate_skills
    ]

    missing = [
        skill for skill in all_required
        if skill.strip().lower() not in candidate_skills
    ]

    if not all_required:
        return 0.0, matched, missing

    if must_have:
        must_matched = sum(
            skill.strip().lower() in candidate_skills
            for skill in must_have
        )

        nice_matched = sum(
            skill.strip().lower() in candidate_skills
            for skill in nice_to_have
        )

        must_score = must_matched / len(must_have)
        nice_score = (
            nice_matched / len(nice_to_have)
            if nice_to_have else 1.0
        )

        score = (must_score * 0.7 + nice_score * 0.3) * 100
    else:
        score = len(matched) / len(all_required) * 100

    return score, matched, missing


def generate_embeddings(
    profile: UserProfile,
    job: Job,
) -> tuple[float, dict[str, int]]:

    profile_text = clean_text(
        f"{profile.target_role or ''} "
        f"{profile.resume_text or ''} "
        f"{' '.join(profile.skills or [])}"
    )[:5500]

    job_text = clean_text(job.jd_text or "")[:5500]

    embeddings, usage = ollama_client.embed(
        texts=[
            f"search_query: {profile_text}",
            f"search_document: {job_text}",
        ],
        model=settings.EMBED_MODEL,
        num_ctx=settings.OLLAMA_EMBED_NUM_CTX,
    )

    similarity = cosine_similarity(embeddings[0], embeddings[1])

    return similarity, usage


def analyze_job_with_llm(
    profile: UserProfile,
    job: Job,
) -> tuple[JobAnalysisOutput, dict[str, int]]:

    messages = [
        {
            "role": "system",
            "content": AGENT2_SYSTEM_PROMPT,
        },
        {
            "role": "user",
            "content": (
                f"JOB DESCRIPTION:\n{clean_text(job.jd_text or '')[:5500]}\n\n"
                f"CANDIDATE PROFILE:\n"
                f"Role: {profile.target_role or 'Not provided'}\n"
                f"Experience: {profile.years_experience or 0} years\n"
                f"Skills: {', '.join(profile.skills or [])}\n"
                f"Resume: {clean_text(profile.resume_text or '')[:2500]}"
            ),
        },
    ]

    content, usage = ollama_client.chat_structured(
        messages=messages,
        schema=JobAnalysisOutput,
        model=settings.LLM_MODEL,
        num_ctx=settings.OLLAMA_NUM_CTX,
        temperature=0.0,
    )

    try:
        analysis = JobAnalysisOutput.model_validate_json(content)
    except Exception:
        content, usage = ollama_client.chat_structured(
            messages=messages,
            schema=JobAnalysisOutput,
            model=settings.LLM_MODEL,
            num_ctx=settings.OLLAMA_NUM_CTX,
            temperature=0.0,
        )
        analysis = JobAnalysisOutput.model_validate_json(content)

    return analysis, usage


def calculate_final_score(
    embedding_score: float,
    skill_score: float,
    rubric_fit: int,
) -> int:

    score = (
        embedding_score * 0.30
        + skill_score * 0.50
        + rubric_fit * 0.20
    )

    return max(0, min(100, round(score)))


def analysis_result_from_job(job: Job, message: str = "") -> dict:
    """Build the API's required analysis result from persisted job data.

    Protected jobs do not need another LLM pass, but their skipped result still
    has to satisfy ``AnalyzeJobResult`` when returned by a response-modelled
    endpoint.
    """
    raw_requirements = (
        job.extracted_reqs
        if isinstance(job.extracted_reqs, dict)
        else {}
    )

    def list_value(key: str) -> list[str]:
        value = raw_requirements.get(key, [])
        return value if isinstance(value, list) else []

    requirements = {
        "must_have_skills": list_value("must_have_skills"),
        "nice_to_have_skills": list_value("nice_to_have_skills"),
        "experience_required": raw_requirements.get("experience_required"),
        "education": raw_requirements.get("education"),
        "summary": raw_requirements.get("summary") or "",
    }

    return {
        "job_id": job.id,
        "title": job.title or "",
        "company": job.company or "",
        "status": job.status,
        "match_score": int(job.match_score or 0),
        "embedding_score": float(job.embedding_score or 0),
        "matched_skills": job.matched_skills or [],
        "missing_skills": job.missing_skills or [],
        "extracted_reqs": requirements,
        "match_reason": job.match_reason or message,
    }


def analyze_single_job(
    db: Session,
    profile: UserProfile,
    job: Job,
) -> dict:

    protected_statuses = {"APPROVED", "SUBMITTED", "SKIPPED"}

    if job.status in protected_statuses:
        return analysis_result_from_job(
            job,
            "Job already processed; skipped re-analysis.",
        )

    if not passes_hard_filter(job, profile):
        job.status = "REJECTED"
        db.commit()
        return analysis_result_from_job(
            job,
            "Job did not meet the hard filter.",
        )

    try:
        embedding_score, embedding_usage = generate_embeddings(profile, job)

        analysis, llm_usage = analyze_job_with_llm(profile, job)

        skill_score, matched, missing = calculate_skill_overlap(
            profile, analysis
        )

        final_score = calculate_final_score(
            embedding_score * 100,
            skill_score,
            analysis.rubric_fit,
        )

        threshold = settings.MATCH_THRESHOLD

        job.embedding_score = round(embedding_score * 100, 2)
        job.match_score = final_score
        job.extracted_reqs = analysis.model_dump()
        job.matched_skills = matched
        job.missing_skills = missing
        job.match_reason = analysis.match_reason
        job.status = "MATCHED" if final_score >= threshold else "REJECTED"

        db.commit()

        log_agent_run(
            db,
            agent_name="agent2_analysis",
            action="analyze_job",
            status="SUCCESS",
            job_id=job.id,
            model_name=settings.LLM_MODEL,
            prompt_tokens=(
                embedding_usage["prompt_tokens"]
                + llm_usage["prompt_tokens"]
            ),
            eval_tokens=llm_usage["eval_tokens"],
            duration_ms=(
                embedding_usage["duration_ms"]
                + llm_usage["duration_ms"]
            ),
            meta={"match_score": final_score},
        )

        return {
            "job_id": job.id,
            "title": job.title,
            "company": job.company,
            "status": job.status,
            "match_score": final_score,
            "embedding_score": job.embedding_score,
            "matched_skills": matched,
            "missing_skills": missing,
            "extracted_reqs": analysis.model_dump(),
            "match_reason": analysis.match_reason,
        }

    except Exception as exc:
        db.rollback()

        log_agent_run(
            db,
            agent_name="agent2_analysis",
            action="analyze_job",
            status="FAILED",
            job_id=job.id,
            model_name=settings.LLM_MODEL,
            error_message=str(exc)[:500],
        )

        job.status = "FAILED"
        return analysis_result_from_job(job, str(exc)[:200])
