"""管理后台请求模型。"""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl


class StudentCreateRequest(BaseModel):
    student_id: str = Field(pattern=r"^\d{8,12}$")
    name: str = Field(min_length=1, max_length=64)
    major: str = Field(min_length=1, max_length=64)
    class_name: str = Field(min_length=1, max_length=64)


class StudentUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    major: str | None = Field(default=None, min_length=1, max_length=64)
    class_name: str | None = Field(default=None, min_length=1, max_length=64)
    status: int | None = Field(default=None, ge=0, le=1)


class ResetPasswordRequest(BaseModel):
    user_id: int = Field(gt=0)
    client_token: UUID


class ResetHandleRequest(BaseModel):
    approve: bool
    handle_note: str | None = Field(default=None, max_length=255)
    client_token: UUID


class AIConfigRequest(BaseModel):
    api_key: str = Field(min_length=1, max_length=512)
    base_url: HttpUrl
    model_name: str = Field(min_length=1, max_length=128)
    client_token: UUID


class SkillUpdateRequest(BaseModel):
    content: str = Field(min_length=1)
    rubric_version: str = Field(min_length=1, max_length=64)
    client_token: UUID


class TaskRetryRequest(BaseModel):
    client_token: UUID


class ConversationDeleteRequest(BaseModel):
    purge_request_id: UUID
    reason: str | None = Field(default=None, max_length=255)


class AppealHandleRequest(BaseModel):
    status: Literal["accepted", "rejected"]
    handle_comment: str = Field(min_length=1, max_length=512)
    client_token: UUID


class CourseUpsertRequest(BaseModel):
    course_code: str = Field(min_length=1, max_length=32)
    course_name: str = Field(min_length=1, max_length=128)
    description: str | None = None
    major: str = Field(min_length=1, max_length=64)
    grade: str | None = Field(default=None, max_length=32)
    class_scope: list[str] | None = None
    status: int = 1


class QuestionUpsertRequest(BaseModel):
    course_id: int
    stem: str = Field(min_length=1)
    question_type: Literal["single", "multiple", "judge", "essay"]
    default_score: float = Field(default=0, ge=0)
    answer: str | None = None
    analysis: str | None = None
    options: list[dict[str, Any]] | None = None


class ReviewTaskUpsertRequest(BaseModel):
    creation_task_id: int
    title: str = Field(min_length=1, max_length=128)
    anonymous: bool = True
    assign_mode: Literal["random", "class", "manual"] = "class"
    reviews_per_student: int = Field(default=3, ge=1, le=20)
    min_reviews_per_work: int = Field(default=1, ge=1, le=20)
    dimensions: list[dict[str, Any]]
    comment_min_length: int = Field(default=15, ge=1, le=1000)
    start_at: str | None = None
    end_at: str | None = None
