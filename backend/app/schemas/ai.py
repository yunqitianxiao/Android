"""AI 对话合同模型。"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    conversation_id: int | None = None
    message: str = Field(min_length=1, max_length=2000)
    request_id: UUID
    regenerate: bool = False
    client_token: UUID | None = None

    @field_validator("message")
    @classmethod
    def require_non_blank(cls, value: str) -> str:
        """保留原始换行但拒绝纯空白，避免空问题占用一次 AI 调用。"""
        if not value.strip():
            raise ValueError("消息不能为空")
        return value


class ConversationCreateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=128)
    client_token: UUID | None = None


class ChatReplyData(BaseModel):
    conversation_id: int
    message_id: int
    request_id: str
    reply: str | None
    status: str
    error_type: str | None
    retryable: bool


class ConversationItem(BaseModel):
    id: int
    title: str
    last_message_at: datetime | None
    message_count: int


class MessageItem(BaseModel):
    message_id: int
    role: str
    content: str | None
    status: str
    error_type: str | None
    request_id: str
    created_at: datetime
