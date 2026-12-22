"""学生画像查询、重分析与删除联动申请接口。"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.core.deps import DbSession, StudentUser
from app.core.response import request_id_of, success
from app.schemas.common import PageParams
from app.schemas.portrait import PurgeRequest, ReanalyzeRequest
from app.services.portrait_service import PortraitService


router = APIRouter(prefix="/portrait", tags=["媒介素养画像"])


@router.get("/current")
def current(user: StudentUser, request: Request, db: DbSession):
    return success(
        PortraitService.get_current(db, user.id, teacher_view=False),
        request_id_of(request),
    )


@router.get("/history")
def history(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        PortraitService.history(
            db, user.id, params.page, params.page_size, teacher_view=False
        ),
        request_id_of(request),
    )


@router.get("/evidence")
def evidence(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    dimension_key: str | None = None,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        PortraitService.evidence(
            db,
            user.id,
            params.page,
            params.page_size,
            dimension_key,
            teacher_view=False,
        ),
        request_id_of(request),
    )


@router.post("/reanalyze")
def reanalyze(
    payload: ReanalyzeRequest,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    data = PortraitService.request_reanalyze(
        db,
        user.id,
        str(payload.client_token),
        payload.trigger,
        payload.conversation_ids,
    )
    return success(data, request_id_of(request))


@router.post("/purge")
def purge(payload: PurgeRequest, user: StudentUser, request: Request, db: DbSession):
    data = PortraitService.request_purge(
        db,
        user.id,
        payload.scope,
        payload.conversation_ids,
        str(payload.purge_request_id),
        payload.reason,
    )
    return success(data, request_id_of(request))
