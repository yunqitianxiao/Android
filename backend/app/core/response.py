"""统一响应构造与分页结构。

HTTP 状态始终为 200，客户端只读取 envelope.code。这样代理层不会把业务失败误判为
传输失败，所有失败都能附带 request_id 便于前后端定位。
"""

from __future__ import annotations

from typing import Any


def success(data: Any = None, request_id: str = "") -> dict[str, Any]:
    return {
        "code": 200,
        "message": "success",
        "data": data,
        "request_id": request_id,
    }


def failure(code: int, message: str, data: Any, request_id: str) -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "data": data,
        "request_id": request_id,
    }


def paged(items: list[Any], total: int, page: int, page_size: int) -> dict[str, Any]:
    """分页字段名固定，避免各列表接口自行命名造成前端分支。"""
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items,
    }


def request_id_of(request: Any, fallback: str = "") -> str:
    """异常处理器和普通接口共用同一提取逻辑。"""
    return getattr(getattr(request, "state", None), "request_id", fallback)
