import os
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.schemas import RefineSearchRequest
from app.modules.agent1_search.service import run_job_search

router = APIRouter(prefix="/api/search", tags=["Agent 1 - Job Search"])


class SearchRunRequest(BaseModel):
    query: str | None = None
    sources: list[Literal["mock_portal", "arbeitnow"]] = Field(
        default_factory=lambda: ["mock_portal"]
    )
    filter_by_query: bool = False
    max_results: int = Field(default=20, ge=1, le=100)


class SearchRunResponse(BaseModel):
    inserted_count: int
    skipped_duplicates: int
    sources_checked: list[str]
    inserted_job_ids: list[str]
    errors: list[str]


class RefineSearchResponse(SearchRunResponse):
    suggested_keywords: list[str]


@router.post("/run", response_model=SearchRunResponse)
def trigger_search(payload: SearchRunRequest, db: Session = Depends(get_db)):
    keywords = [payload.query.strip()] if payload.query and payload.query.strip() else []
    result = run_job_search(
        db,
        action="search_run",
        sources=payload.sources,
        keywords=keywords,
        filter_by_keywords=payload.filter_by_query,
        max_results=payload.max_results,
    )
    return result


@router.post("/refine", response_model=RefineSearchResponse)
def refine_search(payload: RefineSearchRequest, db: Session = Depends(get_db)):
    sources = ["mock_portal"]
    if os.getenv("ENABLE_ARBEITNOW", "false").lower() == "true":
        sources.append("arbeitnow")

    keywords = [k.strip() for k in payload.suggested_keywords if k and k.strip()]
    if payload.original_role.strip():
        keywords.append(payload.original_role.strip())

    result = run_job_search(
        db,
        action="search_refine",
        sources=sources,
        keywords=keywords,
        filter_by_keywords=True,
        exclude_job_ids=payload.exclude_job_ids,
        max_results=payload.max_results,
        meta_extra={
            "original_role": payload.original_role,
            "reason": payload.reason,
        },
    )
    result["suggested_keywords"] = payload.suggested_keywords
    return result
