"""异步任务监控与 dead 任务人工重试。"""

from typing import Any

from fastapi import APIRouter, Request

from app.core.deps import DbSession, TeacherUser
from app.core.response import request_id_of, success
from app.schemas.admin import TaskRetryRequest
from app.schemas.common import PageParams
from app.services.task_service import TaskService


router = APIRouter(prefix="/tasks", tags=["管理-异步任务"])


@router.get("")
def list_tasks(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
    task_type: str | None = None,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        TaskService.list_tasks(
            db, params.page, params.page_size, status, task_type
        ),
        request_id_of(request),
    )


@router.post("")
def enqueue_task(
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    from app.services.task_service import TaskService

    allowed = {
        "portrait_analyze",
        "review_assign",
        "deadline_scan",
        "purge_conversation",
        "draft_cleanup",
    }
    task_type = str(payload.get("task_type", ""))
    if task_type not in allowed:
        from app.core.errors import BizError, ErrorCode

        raise BizError(ErrorCode.INTERNAL_ERROR, "不支持的异步任务类型")
    task_payload = payload.get("payload") or {}
    idem_key = str(payload.get("idem_key", ""))
    if not idem_key:
        from app.core.errors import BizError, ErrorCode

        raise BizError(ErrorCode.INTERNAL_ERROR, "idem_key 不能为空")
    task = TaskService.enqueue(db, task_type, task_payload, idem_key)
    return success(
        {"task_id": task.id, "status": task.status}, request_id_of(request)
    )


@router.post("/{task_id}/retry")
def retry(
    task_id: int,
    payload: TaskRetryRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    data = TaskService.retry_dead(
        db, user.id, task_id, str(payload.client_token)
    )
    return success(data, request_id_of(request))
