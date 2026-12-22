"""管理员互评规则、统计、发布与申诉处理。"""

from typing import Any

from fastapi import APIRouter, Request

from app.core.deps import DbSession, TeacherUser
from app.core.errors import BizError, ErrorCode
from app.core.response import request_id_of, success
from app.schemas.admin import AppealHandleRequest, ReviewTaskUpsertRequest
from app.schemas.common import PageParams
from app.services.review_service import ReviewService


router = APIRouter(prefix="/reviews", tags=["管理-互评"])


@router.post("")
def create_review(
    payload: ReviewTaskUpsertRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        ReviewService.admin_create(db, user.id, payload.model_dump()),
        request_id_of(request),
    )


@router.get("")
def list_reviews(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        ReviewService.admin_list(db, params.page, params.page_size),
        request_id_of(request),
    )


@router.get("/{review_task_id}/statistics")
def statistics(
    review_task_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        ReviewService.statistics(db, review_task_id), request_id_of(request)
    )


@router.get("/{review_task_id}/scores")
def scores(
    review_task_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        ReviewService.admin_scores(
            db, review_task_id, params.page, params.page_size
        ),
        request_id_of(request),
    )


@router.get("/{review_task_id}/appeals")
def appeals_by_task(
    review_task_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        ReviewService.admin_appeals_by_task(db, review_task_id),
        request_id_of(request),
    )


@router.post("/{review_task_id}/publish")
def publish(
    review_task_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
    payload: dict[str, Any] | None = None,
):
    client_token = str((payload or {}).get("client_token", "publish-default"))
    return success(
        ReviewService.publish(
            db, user.id, review_task_id, client_token
        ),
        request_id_of(request),
    )


@router.get("/appeals")
def appeals(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        ReviewService.list_appeals(
            db, params.page, params.page_size, status
        ),
        request_id_of(request),
    )


@router.post("/appeals/{appeal_id}/resolve")
def resolve_appeal(
    appeal_id: int,
    payload: dict[str, Any],
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    result = str(payload.get("result") or "")
    if result not in {"uphold", "dismiss"}:
        raise BizError(ErrorCode.STUDENT_ID_INVALID, "result 必须为 uphold 或 dismiss")
    comment = str(payload.get("comment") or "").strip()
    if not comment:
        raise BizError(ErrorCode.STUDENT_ID_INVALID, "仲裁意见不能为空")
    status = "accepted" if result == "uphold" else "rejected"
    return success(
        ReviewService.handle_appeal(db, user.id, appeal_id, status, comment),
        request_id_of(request),
    )


@router.post("/appeals/{appeal_id}/handle")
def handle_appeal(
    appeal_id: int,
    payload: AppealHandleRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    return success(
        ReviewService.handle_appeal(
            db,
            user.id,
            appeal_id,
            payload.status,
            payload.handle_comment,
        ),
        request_id_of(request),
    )
