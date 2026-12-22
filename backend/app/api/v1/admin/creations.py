"""管理员创作任务、作品版本与反馈接口。"""

from typing import Any

from fastapi import APIRouter, Request

from app.core.deps import DbSession, TeacherUser
from app.core.response import request_id_of, success
from app.schemas.common import PageParams
from app.services.creation_service import CreationService


router = APIRouter(prefix="/creations", tags=["管理-创作"])


@router.get("")
def list_tasks(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CreationService.admin_list_tasks(db, params.page, params.page_size),
        request_id_of(request),
    )


@router.post("")
def create_task(
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.admin_create_task(db, user.id, payload),
        request_id_of(request),
    )


@router.put("/{task_id}")
def update_task(
    task_id: int,
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.admin_update_task(db, user.id, task_id, payload),
        request_id_of(request),
    )


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.admin_delete_task(db, user.id, task_id),
        request_id_of(request),
    )


@router.get("/works/{work_id}/assist-logs")
def assist_logs(
    work_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 50,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CreationService.admin_assist_logs(
            db, work_id, params.page, params.page_size
        ),
        request_id_of(request),
    )


@router.get("/{task_id}/works")
def works(
    task_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CreationService.admin_works(
            db, task_id, params.page, params.page_size
        ),
        request_id_of(request),
    )


@router.get("/works/{work_id}/versions")
def versions(
    work_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CreationService.versions(db, work_id, params.page, params.page_size),
        request_id_of(request),
    )


@router.post("/works/{work_id}/feedback")
def feedback(
    work_id: int,
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.feedback(
            db, user.id, work_id, str(payload.get("feedback", ""))
        ),
        request_id_of(request),
    )
