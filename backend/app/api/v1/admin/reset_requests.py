"""找回密码申请审核。"""

from fastapi import APIRouter, Request

from app.core.deps import DbSession, TeacherUser
from app.core.response import request_id_of, success
from app.schemas.admin import ResetHandleRequest
from app.schemas.common import PageParams
from app.services.auth_service import AuthService


router = APIRouter(tags=["管理-找回申请"])


@router.get("/reset-requests")
def list_reset_requests(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    status: str | None = None,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        AuthService.list_reset_requests(
            db, params.page, params.page_size, status
        ),
        request_id_of(request),
    )


@router.post("/reset-requests/{request_pk}/handle")
def handle_reset_request(
    request_pk: int,
    payload: ResetHandleRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    data = AuthService.handle_reset_request(
        db,
        user.id,
        request_pk,
        payload.approve,
        payload.handle_note,
        str(payload.client_token),
    )
    return success(data, request_id_of(request))
