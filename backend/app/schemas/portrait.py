"""画像查询、人工修正与删除联动请求模型。"""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class ReanalyzeRequest(BaseModel):
    client_token: UUID
    trigger: Literal["manual", "threshold"] = "manual"
    conversation_ids: list[int] | None = None


class PurgeRequest(BaseModel):
    scope: Literal["conversation", "all"]
    conversation_ids: list[int] | None = None
    purge_request_id: UUID
    reason: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def validate_scope(self) -> "PurgeRequest":
        """会话范围必须有 ID，全量范围不得夹带会话 ID，避免删除边界含糊。"""
        if self.scope == "conversation" and not self.conversation_ids:
            raise ValueError("conversation scope requires conversation_ids")
        if self.scope == "all" and self.conversation_ids:
            raise ValueError("all scope must not include conversation_ids")
        return self


class CorrectionRequest(BaseModel):
    dimensions: dict[str, Any]
    change_note: str = Field(min_length=1, max_length=255)
    client_token: UUID


class ReviewPortraitRequest(BaseModel):
    change_note: str = Field(default="教师复核", max_length=255)
    client_token: UUID
