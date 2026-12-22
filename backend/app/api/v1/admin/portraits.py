"""教师画像管理：学生列表、证据、修正、复核和删除联动。"""

from uuid import uuid4

from fastapi import APIRouter, Header, Request

from app.core.deps import DbSession, TeacherUser
from app.core.errors import BizError, ErrorCode
from app.core.response import request_id_of, success
from app.models.user import User
from app.schemas.common import PageParams
from app.schemas.portrait import CorrectionRequest, ReanalyzeRequest, ReviewPortraitRequest
from app.services.portrait_service import PortraitService
from app.services.course_service import CourseService


router = APIRouter(prefix="/portraits", tags=["管理-画像"])


@router.get("")
def list_portraits(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    class_name: str | None = None,
    keyword: str | None = None,
    status: str | None = None,
):
    params = PageParams(page=page, page_size=page_size)
    from sqlalchemy import or_, select

    conditions = [User.is_deleted.is_(False)]
    scope = CourseService.teacher_scope(db, user.id)
    if scope is not None:
        conditions.append(User.class_name.in_(scope))
    if class_name:
        conditions.append(User.class_name == class_name)
    if keyword:
        pattern = f"%{keyword.strip()}%"
        conditions.append(or_(User.student_id.like(pattern), User.name.like(pattern)))
    rows = db.scalars(
        select(User).where(*conditions).order_by(User.student_id)
    ).all()
    items = []
    for row in rows:
        current = PortraitService.get_current(db, row.id, teacher_view=True)
        if status and current["overall_status"] != status:
            continue
        items.append(
            {
                "user_id": row.id,
                "student_id": row.student_id,
                "name": row.name,
                "class_name": row.class_name,
                "version": current["version"],
                "overall_status": current["overall_status"],
                "evidence_count": current["evidence_count"],
                "reviewed": current["reviewed"],
                "updated_at": current["updated_at"],
            }
        )
    total = len(items)
    offset = (params.page - 1) * params.page_size
    return success(
        {
            "total": total,
            "page": params.page,
            "page_size": params.page_size,
            "items": items[offset : offset + params.page_size],
        },
        request_id_of(request),
    )


@router.get("/{target_user_id}")
def current(
    target_user_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    _ensure_student(db, target_user_id, user.id)
    return success(
        PortraitService.get_current(db, target_user_id, teacher_view=True),
        request_id_of(request),
    )


@router.get("/{target_user_id}/history")
def history(
    target_user_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    _ensure_student(db, target_user_id, user.id)
    params = PageParams(page=page, page_size=page_size)
    return success(
        PortraitService.history(
            db, target_user_id, params.page, params.page_size, teacher_view=True
        ),
        request_id_of(request),
    )


@router.get("/{target_user_id}/evidence")
def evidence(
    target_user_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    dimension_key: str | None = None,
):
    _ensure_student(db, target_user_id, user.id)
    params = PageParams(page=page, page_size=page_size)
    return success(
        PortraitService.evidence(
            db,
            target_user_id,
            params.page,
            params.page_size,
            dimension_key,
            teacher_view=True,
        ),
        request_id_of(request),
    )


@router.put("/{target_user_id}/correction")
def correction(
    target_user_id: int,
    payload: CorrectionRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    _ensure_student(db, target_user_id, user.id)
    data = PortraitService.correct(
        db,
        target_user_id,
        user.id,
        payload.dimensions,
        payload.change_note,
    )
    return success(data, request_id_of(request))


@router.post("/{target_user_id}/review")
def review(
    target_user_id: int,
    payload: ReviewPortraitRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    _ensure_student(db, target_user_id, user.id)
    data = PortraitService.review(
        db, target_user_id, user.id, payload.change_note
    )
    return success(data, request_id_of(request))


@router.post("/{target_user_id}/reanalyze")
def reanalyze(
    target_user_id: int,
    payload: ReanalyzeRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    _ensure_student(db, target_user_id, user.id)
    data = PortraitService.request_reanalyze(
        db,
        target_user_id,
        str(payload.client_token),
        payload.trigger,
        payload.conversation_ids,
    )
    return success(data, request_id_of(request))


@router.post("/{target_user_id}/purge")
def purge(
    target_user_id: int,
    request: Request,
    db: DbSession,
    user: TeacherUser,
    purge_request_id: str | None = Header(default=None),
):
    _ensure_student(db, target_user_id, user.id)
    data = PortraitService.request_purge(
        db,
        target_user_id,
        "all",
        None,
        purge_request_id or str(uuid4()),
        "teacher requested purge",
    )
    return success(data, request_id_of(request))


def _ensure_student(db, user_id: int, teacher_id: int) -> None:
    row = db.get(User, user_id)
    if row is None or row.is_deleted:
        raise BizError(ErrorCode.NOT_FOUND, "学生不存在")
    if not CourseService.teacher_can_access_student(db, teacher_id, row):
        raise BizError(ErrorCode.COURSE_SCOPE_FORBIDDEN, "无权查看该课程数据")
