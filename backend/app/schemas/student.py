"""学生端写接口请求模型。

必填字段交给 Pydantic 校验，缺失时由全局处理器统一返回 40001，
避免字典下标 KeyError 冒泡成 50000。
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class WorkCreateRequest(BaseModel):
    task_id: int = Field(gt=0)
    title: str | None = None
    client_token: str | None = None


class WorkUpdateRequest(BaseModel):
    title: str | None = None
    content: str | None = None
    file_ids: list[int] | None = None
    client_version: int | None = Field(default=None, ge=1)


class DraftSaveRequest(BaseModel):
    client_version: int = Field(ge=1)
    content: str | None = None
    file_ids: list[int] | None = None


class WorkSubmitRequest(BaseModel):
    client_version: int = Field(ge=1)
    title: str | None = None
    content: str | None = None
    file_id: int | None = None
    # 必须显式提交 true/false；None 表示调用方漏传，由服务层返回 40001。
    ai_declared: bool | None = None
    client_token: str | None = None


class AIAssistRequest(BaseModel):
    work_id: int = Field(gt=0)
    assist_type: str | None = None
    client_token: str | None = None


class ReviewScoreRequest(BaseModel):
    scores: dict[str, Any]
    comment: str
    client_token: str | None = None


class AppealCreateRequest(BaseModel):
    score_id: int = Field(gt=0)
    appeal_reason: str
