import json
import re
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from fpdf import FPDF
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.models import Application, Job, UserProfile
from app.core.ollama_client import log_agent_run

SCREENSHOTS_DIR = Path("data/screenshots")
EMAIL_DRAFTS_DIR = Path("data/email_drafts")
FIXTURES_DIR = Path("app/fixtures")


def safe_filename(raw_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", raw_id.strip())
    return cleaned[:60] if cleaned else "job"


def normalize_text(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def lookup_answer_in_dict(question: str, answers: dict[str, str]) -> str | None:
    if not answers:
        return None
    if question in answers and str(answers[question]).strip():
        return str(answers[question]).strip()
    q_norm = normalize_text(question)
    for k, v in answers.items():
        k_norm = normalize_text(k)
        if k_norm and str(v).strip() and (k_norm == q_norm or k_norm in q_norm):
            return str(v).strip()
    return None


def match_select_option(desired: str, options: list[str]) -> str | None:
    desired_clean = desired.strip()
    if desired_clean in options:
        return desired_clean
    desired_lower = desired_clean.lower()
    for opt in options:
        if opt.strip().lower() == desired_lower:
            return opt
    return None


def call_agent3_answer_field(
    *,
    profile_id: str,
    job_id: str,
    question: str,
    field_type: str,
    options: list[str] | None,
    max_chars: int | None = 500,
) -> tuple[dict[str, Any] | None, str | None]:
    url = f"{settings.INTERNAL_API_BASE_URL.rstrip('/')}/api/ai/answer-field"
    payload = {
        "profile_id": profile_id,
        "job_id": job_id,
        "question": question,
        "field_type": field_type,
        "options": options,
        "max_chars": max_chars,
    }
    try:
        resp = httpx.post(url, json=payload, timeout=30.0)
        if resp.status_code != 200:
            return None, f"HTTP {resp.status_code} from /api/ai/answer-field"
        return resp.json(), None
    except httpx.HTTPError as exc:
        return None, f"Agent 3 callback unreachable: {exc}"


def _build_demo_pdf(relative_path: str, profile: UserProfile, app_row: Application) -> None:
    pdf_path = Path(relative_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    if pdf_path.exists():
        return
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=14)
    pdf.multi_cell(pdf.epw, 8, f"{profile.full_name} - {profile.target_role}", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", size=10)
    pdf.multi_cell(pdf.epw, 6, f"Email: {profile.email} | Phone: {profile.phone or ''}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.multi_cell(pdf.epw, 6, f"Summary: {app_row.tailored_summary or ''}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    for bullet in app_row.tailored_bullets or []:
        pdf.multi_cell(pdf.epw, 6, f"- {bullet}", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(pdf_path))


def seed_demo_data(db: Session) -> dict[str, Any]:
    profile_data = json.loads((FIXTURES_DIR / "sample_profile.json").read_text(encoding="utf-8"))
    app_data = json.loads((FIXTURES_DIR / "sample_app_package.json").read_text(encoding="utf-8"))

    profile = db.get(UserProfile, profile_data["id"])
    if profile is None:
        profile = UserProfile(**profile_data)
        db.add(profile)
        db.commit()
        db.refresh(profile)

    job = db.get(Job, app_data["job_id"])
    if job is None:
        return {
            "ok": False,
            "error": f"Job '{app_data['job_id']}' not found. Run POST /api/search/run first.",
        }

    app_row = db.scalar(select(Application).where(Application.job_id == job.id))
    if app_row is None:
        app_row = Application(
            id=app_data["application_id"],
            job_id=job.id,
            profile_id=profile.id,
            cover_note=app_data.get("cover_note"),
            tailored_summary=app_data.get("tailored_summary"),
            tailored_bullets=app_data.get("tailored_bullets", []),
            answers=app_data.get("answers", {}),
            tailored_resume_path=app_data.get("tailored_resume_path"),
            user_approved=False,
            status="PENDING_APPROVAL",
        )
        db.add(app_row)
    else:
        app_row.cover_note = app_data.get("cover_note")
        app_row.tailored_summary = app_data.get("tailored_summary")
        app_row.tailored_bullets = app_data.get("tailored_bullets", [])
        app_row.answers = app_data.get("answers", {})
        app_row.tailored_resume_path = app_data.get("tailored_resume_path")
        app_row.user_approved = False
        app_row.status = "PENDING_APPROVAL"
        app_row.submission_result = None
        app_row.screenshot_path = None

    job.status = "PENDING_APPROVAL"
    db.commit()
    db.refresh(app_row)

    if app_row.tailored_resume_path:
        _build_demo_pdf(app_row.tailored_resume_path, profile, app_row)

    return {
        "ok": True,
        "profile_id": profile.id,
        "job_id": job.id,
        "application_id": app_row.id,
        "status": app_row.status,
        "tailored_resume_path": app_row.tailored_resume_path,
    }


def _save_email_draft(
    db: Session,
    job: Job,
    profile: UserProfile,
    app_row: Application,
) -> dict[str, Any]:
    EMAIL_DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    parsed = urlparse(job.apply_url)
    to_addr = unquote(parsed.path or "").strip() or "careers@example.com"
    qs = parse_qs(parsed.query)
    subject = qs.get("subject", [f"Application: {job.title} - {profile.full_name}"])[0]

    body_lines = [
        app_row.cover_note or f"Dear {job.company} Team,\n\nPlease find my application for {job.title}.",
        "",
    ]
    if app_row.tailored_summary:
        body_lines.append(f"Summary: {app_row.tailored_summary}")
    for bullet in app_row.tailored_bullets or []:
        body_lines.append(f"- {bullet}")
    body_lines.extend(["", f"Best regards,\n{profile.full_name}\n{profile.email}"])
    if profile.phone:
        body_lines.append(profile.phone)

    msg = EmailMessage()
    msg["From"] = profile.email
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.set_content("\n".join(body_lines))

    attached_pdf = None
    if app_row.tailored_resume_path:
        pdf_path = Path(app_row.tailored_resume_path)
        if pdf_path.exists():
            msg.add_attachment(
                pdf_path.read_bytes(),
                maintype="application",
                subtype="pdf",
                filename=pdf_path.name,
            )
            attached_pdf = pdf_path.as_posix()

    draft_path = EMAIL_DRAFTS_DIR / f"{safe_filename(job.id)}.eml"
    draft_path.write_bytes(msg.as_bytes())
    rel_path = draft_path.as_posix()

    result_msg = f"Email draft saved to {rel_path} for manual sending (to: {to_addr})."
    app_row.status = "SUBMITTED"
    app_row.submission_result = result_msg
    job.status = "SUBMITTED"
    db.commit()

    log_agent_run(
        db,
        agent_name="agent4_apply",
        action="draft_email",
        status="SUCCESS",
        job_id=job.id,
        meta={"to": to_addr, "draft_path": rel_path, "attached_pdf": attached_pdf},
    )
    return {
        "job_id": job.id,
        "status": "SUBMITTED",
        "apply_type": job.apply_type,
        "submission_result": result_msg,
        "screenshot_path": None,
        "draft_path": rel_path,
        "callback_warnings": [],
    }


def _submit_mock_form(
    db: Session,
    job: Job,
    profile: UserProfile,
    app_row: Application,
    *,
    headless: bool = False,
) -> dict[str, Any]:
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    screenshot_rel = (SCREENSHOTS_DIR / f"{safe_filename(job.id)}.png").as_posix()
    callback_warnings: list[str] = []
    answered_via_agent3: list[str] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless, slow_mo=250 if not headless else 0)
            page = browser.new_page()
            try:
                page.goto(job.apply_url, wait_until="domcontentloaded", timeout=15000)
                page.locator("#full_name").fill(profile.full_name)
                page.locator("#email").fill(profile.email)
                if profile.phone:
                    page.locator("#phone").fill(profile.phone)

                if app_row.tailored_resume_path:
                    pdf_path = Path(app_row.tailored_resume_path)
                    if pdf_path.exists():
                        page.locator("#resume").set_input_files(str(pdf_path.resolve()))

                if app_row.cover_note:
                    page.locator("#cover_note").fill(app_row.cover_note)

                q_locators = page.locator("[data-question]")
                for idx in range(q_locators.count()):
                    el = q_locators.nth(idx)
                    q_text = (el.get_attribute("data-question") or "").strip()
                    if not q_text:
                        continue

                    tag = el.evaluate("e => e.tagName.toLowerCase()")
                    options: list[str] | None = None
                    field_type = "textarea" if tag == "textarea" else ("select" if tag == "select" else "text")
                    if field_type == "select":
                        raw_opts = el.locator("option").evaluate_all(
                            "els => els.map(o => o.value).filter(v => v !== '')"
                        )
                        options = [str(o) for o in raw_opts]

                    answer = lookup_answer_in_dict(q_text, app_row.answers or {})
                    if answer is None:
                        answer = lookup_answer_in_dict(q_text, profile.default_answers or {})

                    if answer is None:
                        cb_data, cb_err = call_agent3_answer_field(
                            profile_id=profile.id,
                            job_id=job.id,
                            question=q_text,
                            field_type=field_type,
                            options=options,
                        )
                        if cb_data and cb_data.get("answer"):
                            answer = str(cb_data["answer"]).strip()
                            answered_via_agent3.append(q_text)
                            if cb_data.get("needs_user_review"):
                                callback_warnings.append(f"Review suggested for '{q_text}'.")
                        else:
                            callback_warnings.append(
                                f"Skipped unanswered field '{q_text}' ({cb_err or 'empty answer'})."
                            )

                    if answer is not None:
                        if field_type == "select" and options is not None:
                            matched = match_select_option(answer, options)
                            if matched is not None:
                                el.select_option(value=matched)
                            else:
                                callback_warnings.append(
                                    f"Answer '{answer}' did not match select options for '{q_text}'."
                                )
                        else:
                            el.fill(answer)

                page.locator("#apply-form button[type='submit']").click()
                confirmation_el = page.locator("#confirmation")
                confirmation_el.wait_for(state="visible", timeout=10000)
                confirmation_text = (confirmation_el.text_content() or "").strip()
                page.screenshot(path=screenshot_rel, full_page=True)
            finally:
                browser.close()

        succeeded = "Confirmation ID:" in confirmation_text
        new_status = "SUBMITTED" if succeeded else "FAILED"
        app_row.status = new_status
        app_row.submission_result = confirmation_text
        app_row.screenshot_path = screenshot_rel
        job.status = new_status
        db.commit()

        log_agent_run(
            db,
            agent_name="agent4_apply",
            action="submit_mock_form",
            status="SUCCESS" if succeeded else "FAILED",
            job_id=job.id,
            error_message=None if succeeded else confirmation_text,
            meta={
                "confirmation": confirmation_text,
                "screenshot_path": screenshot_rel,
                "answered_via_agent3": answered_via_agent3,
                "callback_warnings": callback_warnings,
            },
        )
        return {
            "job_id": job.id,
            "status": new_status,
            "apply_type": job.apply_type,
            "submission_result": confirmation_text,
            "screenshot_path": screenshot_rel,
            "draft_path": None,
            "callback_warnings": callback_warnings,
        }
    except PlaywrightError as exc:
        err_msg = f"Playwright error: {exc}"
        app_row.status = "FAILED"
        app_row.submission_result = err_msg
        job.status = "FAILED"
        db.commit()

        log_agent_run(
            db,
            agent_name="agent4_apply",
            action="submit_mock_form",
            status="FAILED",
            job_id=job.id,
            error_message=err_msg,
        )
        return {
            "job_id": job.id,
            "status": "FAILED",
            "apply_type": job.apply_type,
            "submission_result": err_msg,
            "screenshot_path": None,
            "draft_path": None,
            "callback_warnings": callback_warnings,
        }


def submit_application(
    db: Session,
    job: Job,
    profile: UserProfile,
    app_row: Application,
    *,
    headless: bool = False,
) -> dict[str, Any]:
    if job.apply_type == "mock_form":
        return _submit_mock_form(db, job, profile, app_row, headless=headless)
    if job.apply_type == "email":
        return _save_email_draft(db, job, profile, app_row)

    msg = f"Automatic submission is not enabled for apply_type='{job.apply_type}'. Apply manually at {job.apply_url}"
    app_row.status = "FAILED"
    app_row.submission_result = msg
    job.status = "FAILED"
    db.commit()
    log_agent_run(
        db,
        agent_name="agent4_apply",
        action="submit_unsupported",
        status="SKIPPED",
        job_id=job.id,
        error_message=msg,
    )
    return {
        "job_id": job.id,
        "status": "FAILED",
        "apply_type": job.apply_type,
        "submission_result": msg,
        "screenshot_path": None,
        "draft_path": None,
        "callback_warnings": [],
    }
