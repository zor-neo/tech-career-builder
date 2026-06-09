from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class RunCreate(BaseModel):
    goal: str | None = None


class AnswerIn(BaseModel):
    value: Any = Field(..., description="Question answer. Shape depends on the question input_type.")


class PolishTextIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class PolishTextOut(BaseModel):
    polishedText: str
    tips: list[str] = Field(default_factory=list)
    generatedBy: str


class QuestionOut(BaseModel):
    id: str
    stage: str
    input_type: str
    prompt: str
    context: str | None = None
    difficulty_level: int | None = None
    can_skip: bool | None = None
    privacy_level: str | None = None
    progress: int
    total: int
    confidence: int
    canComplete: bool | None = None
    choices: list[dict[str, Any]] | None = None
    zones: list[dict[str, Any]] | None = None
    left_label: str | None = None
    right_label: str | None = None
    max: int | None = None
    budget: int | None = None
    min_length: int | None = None
    semantic: bool | None = None
    technicalTerms: dict[str, str] | None = None


class RunOut(BaseModel):
    id: str
    status: str
    current_step: int
    question: QuestionOut | None = None


class AnswerOut(BaseModel):
    run_id: str
    status: str
    profile_delta: dict[str, Any]
    question: QuestionOut | None = None


class ProfileOut(BaseModel):
    user_id: str
    profile: dict[str, Any]
    latest_result: dict[str, Any] | None = None


class RunsOut(BaseModel):
    runs: list[dict[str, Any]]
