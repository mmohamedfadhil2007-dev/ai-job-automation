
import re
import uuid

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.models import Application, Job, UserProfile
from app.core.ollama_client import ollama_client, log_agent_run

from app.modules.agent2_3_ai.schemas_internal import (
    ApplicationContentOutput,
    AnswerFieldOutput,
)
from app.modules.agent2_3_ai.prompts import (
    AGENT3_SYSTEM_PROMPT,
    ANSWER_FIELD_SYSTEM_PROMPT,
)
from app.modules.agent2_3_ai.pdf_builder import build_resume_pdf


def normalize_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def trim_answer(value: str, max_chars: int | None) -> str:
    value = value.strip()

    if not max_chars or len(value) <= max_chars:
        return value

    shortened = value[:max_chars].rstrip()

    if " " in shortened:
        shortened = shortened.rsplit(" ", 1)[0]

    return shortened.rstrip(" ,;:-")


def extract_experience_bullets(resume_text: str) -> list[str]:
    """Extract existing experience statements without inventing details."""
    if not resume_text:
        return []

    lines = resume_text.splitlines()
    bullets = []
    in_experience = False

    section_names = {
        "skills",
        "education",
        "projects",
        "certifications",
        "summary",
        "achievements",
    }

    for line in lines:
        line = line.strip()

        if not line:
            continue

        if line.lower().rstrip(":") == "experience":
            in_experience = True
            continue

        if in_experience:
            if line.lower().rstrip(":") in section_names:
                break

            line = re.sub(r"^[-•*]\s*", "", line).strip()

            if line:
                bullets.append(line)

    return bullets


def generate_application_content(
    profile: UserProfile,
    job: Job,
) -> tuple[ApplicationContentOutput, dict[str, int]]:

    messages = [
        {"role": "system", "content": AGENT3_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"JOB TITLE: {job.title}\n"
                f"COMPANY: {job.company}\n"
                f"JOB DESCRIPTION: {(job.jd_text or '')[:4500]}\n"
                f"REQUIREMENTS: {job.extracted_reqs or {}}\n"
                f"CANDIDATE NAME: {profile.full_name}\n"
                f"TARGET ROLE: {profile.target_role}\n"
                f"EXPERIENCE: {profile.years_experience} years\n"
                f"SKILLS: {profile.skills}\n"
                f"RESUME: {(profile.resume_text or '')[:2500]}\n"
                f"DEFAULT ANSWERS: {profile.default_answers or {}}\n"
                f"SCREENING QUESTIONS: {job.screening_questions or []}\n"
                "Use only supplied facts. Never invent information. "
                "Create tailored_bullets from actual resume experience. "
                "Never include a fictional candidate name or signature."
            ),
        },
    ]

    content, usage = ollama_client.chat_structured(
        messages=messages,
        schema=ApplicationContentOutput,
        model=settings.LLM_MODEL,
        num_ctx=settings.OLLAMA_NUM_CTX,
        temperature=0.0,
    )

    result = ApplicationContentOutput.model_validate_json(content)

    # Deterministic fallback when the LLM returns no experience bullets.
    if not result.tailored_bullets:
        result.tailored_bullets = extract_experience_bullets(
            profile.resume_text or ""
        )

    return result, usage


def prepare_single_application(
    db: Session,
    profile: UserProfile,
    job: Job,
) -> dict:

    existing = (
        db.query(Application)
        .filter(Application.job_id == job.id)
        .first()
    )

    if existing and existing.status == "SUBMITTED":
        return {
            "job_id": job.id,
            "status": "SUBMITTED",
            "error": "Submitted applications cannot be overwritten.",
        }

    if job.status != "MATCHED":
        return {
            "job_id": job.id,
            "status": "SKIPPED",
            "error": "Job is not in MATCHED status.",
        }

    try:
        content, usage = generate_application_content(profile, job)

        screening_answers = {}

        for question in job.screening_questions or []:
            field_result = answer_application_field(
                db,
                profile,
                job,
                question,
            )

            screening_answers[question] = (
                field_result["answer"]
                if (
                    not field_result["needs_user_review"]
                    and field_result["used_default_answer"]
                )
                else ""
            )

        pdf_path = build_resume_pdf(
            profile=profile,
            content=content,
            job_id=job.id,
        )

        application = existing or Application(
            id=uuid.uuid4().hex,
            job_id=job.id,
            profile_id=profile.id,
        )

        if existing is None:
            db.add(application)

        application.cover_note = content.cover_note
        application.tailored_summary = content.tailored_summary
        application.tailored_bullets = content.tailored_bullets
        application.answers = screening_answers
        application.tailored_resume_path = pdf_path
        application.user_approved = False
        application.status = "PENDING_APPROVAL"

        job.status = "PENDING_APPROVAL"

        db.commit()
        db.refresh(application)

        log_agent_run(
            db,
            agent_name="agent3_prep",
            action="prepare_application",
            status="success",
            job_id=job.id,
            model_name=settings.LLM_MODEL,
            prompt_tokens=usage.get("prompt_tokens", 0),
            eval_tokens=usage.get("eval_tokens", 0),
            duration_ms=usage.get("duration_ms", 0),
            meta={
                "application_id": application.id,
                "pdf_path": pdf_path,
            },
        )

        return {
            "application_id": application.id,
            "job_id": job.id,
            "profile_id": profile.id,
            "apply_url": job.apply_url,
            "apply_type": job.apply_type,
            "tailored_summary": content.tailored_summary,
            "tailored_bullets": content.tailored_bullets,
            "cover_note": content.cover_note,
            "answers": screening_answers,
            "tailored_resume_path": pdf_path,
            "user_approved": False,
            "status": "PENDING_APPROVAL",
        }

    except Exception as exc:
        db.rollback()

        log_agent_run(
            db,
            agent_name="agent3_prep",
            action="prepare_application",
            status="failed",
            job_id=job.id,
            model_name=settings.LLM_MODEL,
            error_message=str(exc)[:500],
        )

        return {
            "job_id": job.id,
            "status": "FAILED",
            "error": str(exc)[:200],
        }


def answer_application_field(
    db: Session,
    profile: UserProfile,
    job: Job,
    question: str,
    field_type: str = "text",
    options: list[str] | None = None,
    max_chars: int | None = None,
) -> dict:

    usage = {
        "prompt_tokens": 0,
        "eval_tokens": 0,
        "duration_ms": 0,
    }

    try:
        normalized_question = normalize_key(question)
        defaults = profile.default_answers or {}

        # Deterministic default-answer lookup first.
        for key, value in defaults.items():
            normalized_key = normalize_key(key)

            if (
                normalized_key
                and (
                    normalized_key == normalized_question
                    or normalized_key in normalized_question
                    or normalized_question in normalized_key
                )
            ):
                answer = trim_answer(str(value), max_chars)

                if options and answer not in options:
                    continue

                log_agent_run(
                    db,
                    agent_name="agent3_prep",
                    action="answer_field",
                    status="success",
                    job_id=job.id,
                    meta={
                        "used_default_answer": True,
                        "needs_user_review": False,
                    },
                )

                return {
                    "question": question,
                    "answer": answer,
                    "confidence": "high",
                    "needs_user_review": False,
                    "used_default_answer": True,
                }

        # Send only known profile facts to Ollama.
        profile_facts = {
            "full_name": profile.full_name,
            "email": profile.email,
            "phone": profile.phone,
            "location": profile.location,
            "target_role": profile.target_role,
            "years_experience": profile.years_experience,
            "skills": profile.skills,
            "resume_text": (profile.resume_text or "")[:2500],
            "default_answers": defaults,
        }

        messages = [
            {
                "role": "system",
                "content": ANSWER_FIELD_SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": (
                    f"Question: {question}\n"
                    f"Field type: {field_type}\n"
                    f"Allowed options: {options or 'None'}\n"
                    f"Maximum characters: {max_chars or 'No limit'}\n"
                    f"Known candidate facts: {profile_facts}\n"
                    "Answer only if the supplied facts establish the answer. "
                    "Do not guess salary, visa status, authorization, "
                    "availability, or other missing personal facts."
                ),
            },
        ]

        raw, usage = ollama_client.chat_structured(
            messages=messages,
            schema=AnswerFieldOutput,
            model=settings.LLM_MODEL,
            num_ctx=settings.OLLAMA_NUM_CTX,
            temperature=0.0,
        )

        output = AnswerFieldOutput.model_validate_json(raw)
        answer = output.answer.strip()

        needs_review = output.needs_user_review

        if options:
            if answer not in options:
                answer = ""
                needs_review = True

        if not answer:
            needs_review = True

        answer = trim_answer(answer, max_chars)

        log_agent_run(
            db,
            agent_name="agent3_prep",
            action="answer_field",
            status="success",
            job_id=job.id,
            model_name=settings.LLM_MODEL,
            prompt_tokens=usage.get("prompt_tokens", 0),
            eval_tokens=usage.get("eval_tokens", 0),
            duration_ms=usage.get("duration_ms", 0),
            meta={
                "used_default_answer": False,
                "needs_user_review": needs_review,
            },
        )

        return {
            "question": question,
            "answer": answer,
            "confidence": (
                output.confidence if not needs_review else "low"
            ),
            "needs_user_review": needs_review,
            "used_default_answer": False,
        }

    except Exception as exc:
        db.rollback()

        log_agent_run(
            db,
            agent_name="agent3_prep",
            action="answer_field",
            status="failed",
            job_id=job.id,
            model_name=settings.LLM_MODEL,
            error_message=str(exc)[:500],
        )

        return {
            "question": question,
            "answer": "",
            "confidence": "low",
            "needs_user_review": True,
            "used_default_answer": False,
        }
