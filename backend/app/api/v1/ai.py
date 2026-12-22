"""学生 AI 对话接口。"""

from __future__ import annotations

from uuid import uuid4

from fastapi import APIRouter, Header, Request

from app.core.deps import DbSession, StudentUser
from app.core.response import request_id_of, success
from app.schemas.ai import ChatRequest, ConversationCreateRequest
from app.schemas.common import PageParams
from app.services.chat_service import ChatService


router = APIRouter(prefix="/ai", tags=["AI 助手"])


@router.post("/chat")
def chat(payload: ChatRequest, user: StudentUser, request: Request, db: DbSession):
    # 响应 envelope 的 request_id 与消息幂等键保持一致。
    request.state.request_id = str(payload.request_id)
    data = ChatService.send_message(
        db,
        user_id=user.id,
        conversation_id=payload.conversation_id,
        content=payload.message,
        request_id=str(payload.request_id),
        regenerate=payload.regenerate,
    )
    return success(data, str(payload.request_id))


@router.get("/conversations")
def list_conversations(
    user: StudentUser,
    request: Request,
    db: DbSession,
    page: int = 1,
    page_size: int = 20,
):
    params = PageParams(page=page, page_size=page_size)
    data = ChatService.list_conversations(db, user.id, params.page, params.page_size)
    return success(data, request_id_of(request))


@router.post("/conversations")
def create_conversation(
    payload: ConversationCreateRequest,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    data = ChatService.create_conversation(
        db,
        user.id,
        payload.title,
        str(payload.client_token) if payload.client_token else None,
    )
    return success(data, request_id_of(request))


@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
):
    data = ChatService.get_conversation(db, user.id, conversation_id)
    return success(data, request_id_of(request))


@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    user: StudentUser,
    request: Request,
    db: DbSession,
    x_idempotency_key: str | None = Header(default=None),
):
    purge_id = x_idempotency_key or str(uuid4())
    data = ChatService.delete_conversation(db, user.id, conversation_id, purge_id)
    return success(data, request_id_of(request))
