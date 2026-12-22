"""学生实训创作：任务、草稿、版本化提交与 AI 辅助。"""

from fastapi import APIRouter, Request

from app.core.deps import DbSession, StudentUser
from app.core.response import request_id_of, success
from app.schemas.common import PageParams
from app.schemas.student import (
    AIAssistRequest,
    DraftSaveRequest,
    WorkCreateRequest,
    WorkSubmitRequest,
    WorkUpdateRequest,
)
from app.services.creation_service import CreationService


router = APIRouter(prefix="/creations", tags=["AI 实训创作"])


@router.get("/tasks")
def tasks(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CreationService.student_tasks(
            db, user.id, user.class_name or "", params.page, params.page_size
        ),
        request_id_of(request),
    )


@router.get("/tasks/{task_id}")
def task_detail(
    task_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.student_task_detail(
            db, user.id, user.class_name or "", task_id
        ),
        request_id_of(request),
    )


@router.get("/works/mine")
def my_works(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CreationService.student_my_works(db, user.id, params.page, params.page_size),
        request_id_of(request),
    )


@router.post("/works")
def create_work(
    payload: WorkCreateRequest,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.create_work(
            db, user.id, user.class_name or "", payload.model_dump()
        ),
        request_id_of(request),
    )


@router.get("/works/{work_id}")
def work_detail(
    work_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    work = CreationService._owned_work(db, user.id, work_id)
    return success(CreationService._work_brief(db, work), request_id_of(request))


@router.put("/works/{work_id}")
def update_work(
    work_id: int,
    payload: WorkUpdateRequest,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.update_work(
            db, user.id, work_id, payload.model_dump()
        ),
        request_id_of(request),
    )


@router.put("/works/{work_id}/draft")
def save_draft(
    work_id: int,
    payload: DraftSaveRequest,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.save_draft(
            db, user.id, work_id, payload.model_dump()
        ),
        request_id_of(request),
    )


@router.get("/works/{work_id}/draft")
def get_draft(
    work_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.student_draft(db, user.id, work_id),
        request_id_of(request),
    )


@router.post("/works/{work_id}/submit")
def submit_work(
    work_id: int,
    payload: WorkSubmitRequest,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.submit_work(
            db, user.id, work_id, payload.model_dump()
        ),
        request_id_of(request),
    )


@router.get("/works/{work_id}/versions")
def versions(
    work_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        CreationService.student_versions(
            db, user.id, work_id, params.page, params.page_size
        ),
        request_id_of(request),
    )


@router.post("/ai-assist")
def ai_assist(
    payload: AIAssistRequest,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    return success(
        CreationService.ai_assist(db, user.id, payload.model_dump()),
        request_id_of(request),
    )
