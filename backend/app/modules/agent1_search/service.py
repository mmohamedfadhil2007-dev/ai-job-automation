import hashlib
import html
import os
import re
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.models import Job
from app.core.ollama_client import log_agent_run

STOP_WORDS = {
    "and", "the", "for", "with", "job", "role", "senior", "junior", "intern",
}


def compute_url_hash(apply_url: str) -> str:
    return hashlib.sha256(apply_url.strip().lower().encode("utf-8")).hexdigest()


def clean_text(raw: str | None) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def sanitize_job_id(raw_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "_", raw_id.strip())
    return cleaned[:64] if cleaned else "job_unknown"


def _normalize_work_mode(value: Any) -> str | None:
    if isinstance(value, bool):
        return "remote" if value else None
    if not value:
        return None
    lower = str(value).strip().lower()
    if lower in {"remote", "hybrid", "onsite"}:
        return lower
    return None


def _tokenize_keywords(keywords: list[str]) -> list[str]:
    tokens: list[str] = []
    for kw in keywords:
        for part in re.split(r"[^a-zA-Z0-9+#]+", kw.lower()):
            if len(part) >= 2 and part not in STOP_WORDS and part not in tokens:
                tokens.append(part)
    return tokens


def matches_keywords(job: dict[str, Any], keywords: list[str]) -> bool:
    tokens = _tokenize_keywords(keywords)
    if not tokens:
        return True
    haystack = " ".join([
        str(job.get("title", "")),
        str(job.get("company", "")),
        str(job.get("jd_text", "")),
    ]).lower()
    return any(tok in haystack for tok in tokens)


def fetch_mock_portal_jobs(mock_portal_url: str | None = None) -> list[dict[str, Any]]:
    base_url = (mock_portal_url or os.getenv("MOCK_PORTAL_URL", "http://localhost:3001")).rstrip("/")
    resp = httpx.get(f"{base_url}/api/jobs", timeout=10.0)
    resp.raise_for_status()
    data = resp.json()
    if not isinstance(data, list):
        return []
    normalized: list[dict[str, Any]] = []
    for item in data:
        apply_url = str(item.get("apply_url", "")).strip()
        if not apply_url:
            continue
        raw_id = str(item.get("id") or compute_url_hash(apply_url)[:16])
        normalized.append({
            "id": sanitize_job_id(raw_id),
            "source": str(item.get("source") or "mock_portal")[:50],
            "title": clean_text(item.get("title"))[:255] or "Untitled Role",
            "company": clean_text(item.get("company"))[:255] or "Unknown Company",
            "location": clean_text(item.get("location"))[:255] or None,
            "work_mode": _normalize_work_mode(item.get("work_mode")),
            "apply_url": apply_url,
            "apply_type": str(item.get("apply_type") or "mock_form")[:32],
            "jd_text": clean_text(item.get("jd_text")),
            "screening_questions": [
                clean_text(q) for q in (item.get("screening_questions") or []) if clean_text(q)
            ],
        })
    return normalized


def fetch_arbeitnow_jobs(limit: int = 10) -> list[dict[str, Any]]:
    resp = httpx.get("https://www.arbeitnow.com/api/job-board-api", timeout=15.0)
    resp.raise_for_status()
    payload = resp.json()
    items = payload.get("data", []) if isinstance(payload, dict) else []
    normalized: list[dict[str, Any]] = []
    for item in items:
        apply_url = str(item.get("url", "")).strip()
        if not apply_url:
            continue
        slug = str(item.get("slug") or compute_url_hash(apply_url)[:16])
        job_id = sanitize_job_id(f"arbeitnow_{slug}")
        normalized.append({
            "id": job_id,
            "source": "arbeitnow",
            "title": clean_text(item.get("title"))[:255] or "Untitled Role",
            "company": clean_text(item.get("company_name"))[:255] or "Unknown Company",
            "location": clean_text(item.get("location"))[:255] or None,
            "work_mode": _normalize_work_mode(item.get("remote")),
            "apply_url": apply_url,
            "apply_type": "external_link",
            "jd_text": clean_text(item.get("description")),
            "screening_questions": [],
        })
        if len(normalized) >= max(limit * 3, 30):
            break
    return normalized


def insert_new_jobs(
    db: Session,
    candidates: list[dict[str, Any]],
    *,
    exclude_job_ids: set[str] | None = None,
    max_results: int = 20,
) -> tuple[list[str], int]:
    excluded = exclude_job_ids or set()
    existing_hashes = set(db.scalars(select(Job.url_hash)).all())
    existing_ids = set(db.scalars(select(Job.id)).all())

    inserted_ids: list[str] = []
    skipped = 0

    for item in candidates:
        if len(inserted_ids) >= max_results:
            break
        apply_url = item["apply_url"]
        url_hash = compute_url_hash(apply_url)
        job_id = item["id"]

        if job_id in excluded or job_id in existing_ids or url_hash in existing_hashes:
            skipped += 1
            continue

        row = Job(
            id=job_id,
            source=item["source"],
            url_hash=url_hash,
            title=item["title"],
            company=item["company"],
            location=item.get("location"),
            work_mode=item.get("work_mode"),
            apply_url=apply_url,
            apply_type=item["apply_type"],
            jd_text=item.get("jd_text", ""),
            screening_questions=item.get("screening_questions", []),
            status="FOUND",
        )
        db.add(row)
        existing_hashes.add(url_hash)
        existing_ids.add(job_id)
        inserted_ids.append(job_id)

    if inserted_ids:
        db.commit()
    return inserted_ids, skipped


def run_job_search(
    db: Session,
    *,
    action: str,
    sources: list[str],
    keywords: list[str],
    filter_by_keywords: bool,
    exclude_job_ids: list[str] | None = None,
    max_results: int = 20,
    meta_extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    candidates: list[dict[str, Any]] = []
    errors: list[str] = []
    checked: list[str] = []

    for src in sources:
        checked.append(src)
        try:
            if src == "mock_portal":
                fetched = fetch_mock_portal_jobs()
            elif src == "arbeitnow":
                fetched = fetch_arbeitnow_jobs(limit=max_results)
            else:
                errors.append(f"Unsupported source: {src}")
                continue
        except httpx.HTTPError as exc:
            errors.append(f"{src}: {exc}")
            continue

        if filter_by_keywords and keywords:
            fetched = [j for j in fetched if matches_keywords(j, keywords)]
        candidates.extend(fetched)

    inserted_ids, skipped = insert_new_jobs(
        db,
        candidates,
        exclude_job_ids=set(exclude_job_ids or []),
        max_results=max_results,
    )

    status = "FAILED" if (errors and not inserted_ids and not candidates) else "SUCCESS"
    meta = {
        "sources": checked,
        "keywords": keywords,
        "filter_by_keywords": filter_by_keywords,
        "inserted_count": len(inserted_ids),
        "skipped_duplicates": skipped,
        "errors": errors,
    }
    if meta_extra:
        meta.update(meta_extra)

    log_agent_run(
        db,
        agent_name="agent1_search",
        action=action,
        status=status,
        error_message="; ".join(errors) if errors else None,
        meta=meta,
    )

    return {
        "inserted_count": len(inserted_ids),
        "skipped_duplicates": skipped,
        "sources_checked": checked,
        "inserted_job_ids": inserted_ids,
        "errors": errors,
    }
