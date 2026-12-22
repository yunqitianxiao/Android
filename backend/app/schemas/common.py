"""通用分页参数与响应数据。"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field


T = TypeVar("T")


class PageParams(BaseModel):
    """所有列表接口统一一页最多 100 条，避免一次拉取全量敏感数据。"""

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class PagedData(BaseModel, Generic[T]):
    total: int
    page: int
    page_size: int
    items: list[T]


class Envelope(BaseModel):
    code: int = 200
    message: str = "success"
    data: Any = None
    request_id: str
