
from typing import Literal

from pydantic import BaseModel, Field


class JobAnalysisOutput(BaseModel):
    must_have_skills: list[str]
    nice_to_have_skills: list[str]
    experience_required: str | None = None
    education: str | None = None
    summary: str = ""
    rubric_fit: int = Field(ge=0, le=100)
    match_reason: str


class ApplicationContentOutput(BaseModel):
    tailored_summary: str
    tailored_bullets: list[str] = Field(default_factory=list)
    cover_note: str
    answers: dict[str, str] = Field(default_factory=dict)


class AnswerFieldOutput(BaseModel):
    answer: str = ""
    confidence: Literal["high", "medium", "low"] = "low"
    needs_user_review: bool = True

