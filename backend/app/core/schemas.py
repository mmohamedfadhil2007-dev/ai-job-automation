from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ExtractedRequirements(BaseModel):
    must_have_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)
    experience_required: str | None = None
    education: str | None = None
    summary: str = ""


class AnalyzeJobsRequest(BaseModel):
    profile_id: str = "default_user"
    job_ids: list[str] | None = None
    min_match_score: int | None = None
    auto_refine_if_low: bool = True


class AnalyzeJobResult(BaseModel):
    job_id: str
    title: str
    company: str
    status: str
    match_score: int
    embedding_score: float
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    extracted_reqs: ExtractedRequirements
    match_reason: str


class AnalyzeJobsResponse(BaseModel):
    analyzed_count: int
    matched_count: int
    rejected_count: int
    refined_triggered: bool = False
    results: list[AnalyzeJobResult] = Field(default_factory=list)


class PrepareApplicationsRequest(BaseModel):
    profile_id: str = "default_user"
    job_ids: list[str]


class ApplicationPackageDTO(BaseModel):
    application_id: str
    job_id: str
    profile_id: str
    apply_url: str
    apply_type: str
    tailored_summary: str | None = None
    tailored_bullets: list[str] = Field(default_factory=list)
    cover_note: str | None = None
    answers: dict[str, str] = Field(default_factory=dict)
    tailored_resume_path: str | None = None
    user_approved: bool = False
    status: str


class PrepareApplicationsResponse(BaseModel):
    prepared_count: int
    failed_count: int
    packages: list[ApplicationPackageDTO] = Field(default_factory=list)
    errors: list[dict[str, str]] = Field(default_factory=list)


class AnalyzeAndPrepareRequest(BaseModel):
    profile_id: str = "default_user"
    job_ids: list[str] | None = None
    min_match_score: int | None = None
    max_to_prepare: int = 10
    auto_refine_if_low: bool = True


class AnalyzeAndPrepareResponse(BaseModel):
    analysis: AnalyzeJobsResponse
    preparation: PrepareApplicationsResponse


class AnswerFieldRequest(BaseModel):
    profile_id: str = "default_user"
    job_id: str
    question: str
    field_type: Literal["text", "textarea", "select", "radio", "number", "boolean"] = "text"
    options: list[str] | None = None
    max_chars: int | None = None


class AnswerFieldResponse(BaseModel):
    question: str
    answer: str
    confidence: Literal["high", "medium", "low"] = "medium"
    needs_user_review: bool = False
    used_default_answer: bool = False


class RefineSearchRequest(BaseModel):
    original_role: str
    suggested_keywords: list[str]
    exclude_job_ids: list[str] = Field(default_factory=list)
    reason: str = ""
    max_results: int = 10


class UserProfileUpsert(BaseModel):
    full_name: str
    email: str
    phone: str | None = None
    location: str | None = None
    target_role: str
    preferred_locations: list[str] = Field(default_factory=list)
    work_mode: Literal["remote", "hybrid", "onsite", "any"] | None = "any"
    years_experience: float = 0.0
    skills: list[str] = Field(default_factory=list)
    resume_text: str = ""
    default_answers: dict[str, str] = Field(default_factory=dict)


class UserProfileDTO(UserProfileUpsert):
    model_config = ConfigDict(from_attributes=True)
    id: str
    updated_at: datetime


class JobDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    source: str
    url_hash: str
    title: str
    company: str
    location: str | None = None
    work_mode: str | None = None
    apply_url: str
    apply_type: str
    jd_text: str
    screening_questions: list[str] = Field(default_factory=list)
    status: str
    match_score: int | None = None
    embedding_score: float | None = None
    extracted_reqs: dict[str, Any] | None = None
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    match_reason: str | None = None
    created_at: datetime
    updated_at: datetime


class AgentRunDTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    job_id: str | None = None
    agent_name: str
    action: str
    model_name: str | None = None
    status: str
    prompt_tokens: int
    eval_tokens: int
    duration_ms: int
    error_message: str | None = None
    meta: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
