"""管理端会话查看与删除联动。"""

from uuid import uuid4

from fastapi import APIRouter, Header, Request

from app.core.deps import DbSession, TeacherUser
from app.core.errors import BizError, ErrorCode
from app.core.response import request_id_of, success
from app.schemas.common import PageParams
from app.services.chat_service import ChatService
from app.services.course_service import CourseService
from app.services.portrait_service import PortraitService


router = APIRouter(prefix="/conversations", tags=["管理-对话"])


@router.get("")
def list_conversations(
    user: TeacherUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
    user_id: int | None = None,
):
    params = PageParams(page=page, page_size=page_size)
    return success(
        ChatService.admin_list_conversations(
            db,
            params.page,
            params.page_size,
            user_id,
            CourseService.teacher_scope(db, user.id),
        ),
        request_id_of(request),
    )


@router.get("/{conversation_id}")
def detail(
    conversation_id: int, user: TeacherUser, request: Request, db: DbSession
):
    from app.models.ai_conversation import AIConversation

    row = db.get(AIConversation, conversation_id)
    if row is None or row.is_deleted:
        raise BizError(ErrorCode.NOT_FOUND, "会话不存在")
    from app.models.user import User

    student = db.get(User, row.user_id)
    if student is None or not CourseService.teacher_can_access_student(
        db, user.id, student
    ):
        raise BizError(ErrorCode.COURSE_SCOPE_FORBIDDEN, "无权查看该课程数据")
    return success(
        ChatService.get_conversation(db, row.user_id, conversation_id),
        request_id_of(request),
    )


@router.delete("/{conversation_id}")
def delete(
    conversation_id: int,
    user: TeacherUser,
    request: Request,
    db: DbSession,
    x_idempotency_key: str | None = Header(default=None),
):
    from app.models.ai_conversation import AIConversation

    row = db.get(AIConversation, conversation_id)
    if row is None or row.is_deleted:
        raise BizError(ErrorCode.NOT_FOUND, "会话不存在")
    from app.models.user import User

    student = db.get(User, row.user_id)
    if student is None or not CourseService.teacher_can_access_student(
        db, user.id, student
    ):
        raise BizError(ErrorCode.COURSE_SCOPE_FORBIDDEN, "无权操作该课程数据")
    purge_id = x_idempotency_key or str(uuid4())
    data = ChatService.delete_conversation(
        db, row.user_id, conversation_id, purge_id
    )
    return success(data, request_id_of(request))
