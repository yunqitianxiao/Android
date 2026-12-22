"""AI 会话、多轮上下文和消息状态机。

调用模型前先提交 user(success)+assistant(pending)，因此即使进程在调用中崩溃，
前台也能看到可追溯的 pending 消息。request_id 重复请求命中已有 assistant 行后
直接复用结果，不再进入模型网关。
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BizError, ErrorCode
from app.database.base import now_cn
from app.models.ai_config import AIConfig
from app.models.ai_conversation import AIConversation
from app.models.ai_message import AIMessage
from app.models.operation_log import OperationLog
from app.services.ai_config_service import AIConfigService
from app.services.ai_gateway import AIGateway, AIGatewayError
from app.services.auth_service import audit
from app.services.skill_service import SkillService
from app.services.task_service import TaskService


def _message_reply(row: AIMessage) -> dict[str, Any]:
    """把持久化消息转换成稳定的 ChatReply 结构，成功与失败路径共用。"""
    return {
        "conversation_id": row.conversation_id,
        "message_id": row.id,
        "request_id": row.request_id,
        "reply": row.content if row.status == "success" else None,
        "status": row.status,
        "error_type": row.error_type,
        "retryable": row.status in {"failed", "pending"},
    }


class ChatService:
    @staticmethod
    def _validate_request_id(request_id: str) -> str:
        try:
            return str(UUID(request_id))
        except (ValueError, TypeError, AttributeError) as exc:
            raise BizError(ErrorCode.TEXT_TOO_LONG, "request_id 必须是 UUIDv4") from exc

    @staticmethod
    def _existing(
        db: Session, user_id: int, request_id: str
    ) -> AIMessage | None:
        return db.scalar(
            select(AIMessage).where(
                AIMessage.user_id == user_id,
                AIMessage.request_id == request_id,
                AIMessage.role == "assistant",
                AIMessage.is_deleted.is_(False),
            )
        )

    @staticmethod
    def _raise_existing_failure(row: AIMessage) -> None:
        if row.status == "failed":
            code = (
                ErrorCode.AI_TIMEOUT
                if row.error_type == "timeout"
                else ErrorCode.AI_UNAVAILABLE
            )
            message = (
                "AI 服务响应超时，请稍后重试"
                if code == ErrorCode.AI_TIMEOUT
                else "AI 服务暂不可用，请稍后重试"
            )
            raise BizError(code, message, _message_reply(row))

    @staticmethod
    def _get_conversation(
        db: Session, user_id: int, conversation_id: int | None, content: str
    ) -> AIConversation:
        if conversation_id is None:
            conversation = AIConversation(
                user_id=user_id,
                title=(content.strip()[:28] or "新会话"),
            )
            db.add(conversation)
            db.flush()
            return conversation
        conversation = db.scalar(
            select(AIConversation)
            .where(
                AIConversation.id == conversation_id,
                AIConversation.is_deleted.is_(False),
            )
            .with_for_update()
        )
        if conversation is None:
            raise BizError(ErrorCode.NOT_FOUND, "会话不存在")
        if conversation.user_id != user_id:
            raise BizError(ErrorCode.FORBIDDEN, "无权访问该会话")
        return conversation

    @staticmethod
    def build_context(
        db: Session,
        conversation_id: int,
        max_rounds: int = 10,
        token_budget: int = 3000,
    ) -> list[dict[str, str]]:
        """按预算从最近消息向前保留，最后恢复时间正序。

        项目未引入 tokenizer，后端用字符数保守估计中文 Token 上限；这比截断到固定
        数据库行数更安全，也避免额外依赖改变运行时行为。
        """
        rows = list(
            db.scalars(
                select(AIMessage)
                .where(
                    AIMessage.conversation_id == conversation_id,
                    AIMessage.is_deleted.is_(False),
                    AIMessage.status == "success",
                    AIMessage.role.in_(("user", "assistant")),
                )
                .order_by(AIMessage.created_at.desc(), AIMessage.id.desc())
                .limit(max_rounds * 2)
            ).all()
        )
        selected: list[AIMessage] = []
        chars = 0
        for row in rows:
            amount = len(row.content or "")
            if selected and chars + amount > token_budget:
                break
            selected.append(row)
            chars += amount
        return [
            {"role": row.role, "content": row.content or ""}
            for row in reversed(selected)
        ]

    @staticmethod
    def _mark_failed(
        db: Session,
        message_id: int,
        error_type: str,
    ) -> AIMessage:
        row = db.get(AIMessage, message_id)
        if row is None:
            raise BizError(ErrorCode.INTERNAL_ERROR, "AI 占位消息丢失")
        row.status = "failed"
        row.error_type = error_type
        row.content = None
        db.commit()
        return row

    @staticmethod
    def send_message(
        db: Session,
        *,
        user_id: int,
        conversation_id: int | None,
        content: str,
        request_id: str,
        regenerate: bool = False,
    ) -> dict[str, Any]:
        normalized_request_id = ChatService._validate_request_id(request_id)
        if not content.strip() or len(content.strip()) > 2000:
            raise BizError(ErrorCode.TEXT_TOO_LONG, "消息不能为空且最多 2000 字")

        existing = ChatService._existing(db, user_id, normalized_request_id)
        if existing:
            ChatService._raise_existing_failure(existing)
            return _message_reply(existing)

        conversation = ChatService._get_conversation(
            db, user_id, conversation_id, content
        )
        # 会话行加锁后再次检查，覆盖两个并发请求都错过首次查询的窗口。
        existing = ChatService._existing(db, user_id, normalized_request_id)
        if existing:
            ChatService._raise_existing_failure(existing)
            return _message_reply(existing)
        latest_assistant_id = db.scalar(
            select(AIMessage.id)
            .where(
                AIMessage.conversation_id == conversation.id,
                AIMessage.role == "assistant",
            )
            .order_by(AIMessage.id.desc())
            .limit(1)
        )
        user_message: AIMessage | None = None
        if not regenerate:
            user_message = AIMessage(
                conversation_id=conversation.id,
                user_id=user_id,
                request_id=normalized_request_id,
                role="user",
                content=content.strip(),
                status="success",
            )
            db.add(user_message)
        assistant = AIMessage(
            conversation_id=conversation.id,
            user_id=user_id,
            request_id=normalized_request_id,
            role="assistant",
            content=None,
            status="pending",
            retry_of=latest_assistant_id if regenerate else None,
        )
        db.add(assistant)
        conversation.touch()
        # 先持久化占位状态，模型调用发生在本事务提交之后。
        try:
            db.commit()
        except IntegrityError:
            # 新会话没有既有行可锁；唯一键冲突方回滚，并复用胜出请求的结果。
            db.rollback()
            existing = ChatService._existing(db, user_id, normalized_request_id)
            if existing is None:
                raise
            ChatService._raise_existing_failure(existing)
            return _message_reply(existing)

        config = AIConfigService.active_config(db)
        if config is None:
            failed = ChatService._mark_failed(db, assistant.id, "key_invalid")
            ChatService._raise_existing_failure(failed)

        context = ChatService.build_context(db, conversation.id)
        try:
            result = AIGateway.chat(
                messages=context,
                skill=SkillService.current(),
                config=config,
                timeout=30,
                retry=1,
            )
        except AIGatewayError as exc:
            failed = ChatService._mark_failed(db, assistant.id, exc.error_type)
            ChatService._raise_existing_failure(failed)
            raise AssertionError("unreachable")

        assistant.content = result["content"]
        assistant.status = "success"
        assistant.error_type = None
        assistant.token_usage = result.get("usage")
        conversation.last_message_at = now_cn()
        db.commit()

        # 画像只在成功消息达到阈值后入队，AI 主链路不等待画像执行。
        success_user_count = db.scalar(
            select(func.count(AIMessage.id)).where(
                AIMessage.conversation_id == conversation.id,
                AIMessage.role == "user",
                AIMessage.status == "success",
                AIMessage.is_deleted.is_(False),
            )
        ) or 0
        if success_user_count >= 5:
            TaskService.enqueue(
                db,
                "portrait_analyze",
                {
                    "user_id": user_id,
                    "conversation_ids": [conversation.id],
                    "trigger": "threshold",
                },
                idem_key=f"portrait:{user_id}:{conversation.id}:{success_user_count}",
            )
        return _message_reply(assistant)

    @staticmethod
    def list_conversations(
        db: Session, user_id: int, page: int, page_size: int
    ) -> dict[str, Any]:
        conditions = [
            AIConversation.user_id == user_id,
            AIConversation.is_deleted.is_(False),
        ]
        total = db.scalar(select(func.count(AIConversation.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(AIConversation)
            .where(*conditions)
            .order_by(AIConversation.last_message_at.desc(), AIConversation.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": row.id,
                    "title": row.title,
                    "last_message_at": row.last_message_at,
                    "message_count": row.message_count,
                }
                for row in rows
            ],
        }

    @staticmethod
    def create_conversation(
        db: Session,
        user_id: int,
        title: str | None,
        client_token: str | None,
    ) -> dict[str, Any]:
        if client_token:
            request_key = f"conversation:{user_id}:{client_token}"
            existing_log = db.scalar(
                select(OperationLog).where(
                    OperationLog.action == "create_conversation",
                    OperationLog.request_id == request_key,
                )
            )
            if existing_log and existing_log.target_id:
                found = db.get(AIConversation, int(existing_log.target_id))
            else:
                found = None
            if found and not found.is_deleted:
                return {
                    "id": found.id,
                    "title": found.title,
                    "last_message_at": found.last_message_at,
                    "message_count": found.message_count,
                }
        row = AIConversation(user_id=user_id, title=(title or "新会话")[:128])
        db.add(row)
        db.flush()
        if client_token:
            audit(
                db,
                operator_id=user_id,
                operator_role="student",
                action="create_conversation",
                target_type="ai_conversation",
                target_id=row.id,
                request_id=f"conversation:{user_id}:{client_token}",
            )
        db.commit()
        return {
            "id": row.id,
            "title": row.title,
            "last_message_at": row.last_message_at,
            "message_count": row.message_count,
        }

    @staticmethod
    def get_conversation(
        db: Session, user_id: int, conversation_id: int
    ) -> dict[str, Any]:
        conversation = db.get(AIConversation, conversation_id)
        if conversation is None or conversation.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "会话不存在")
        if conversation.user_id != user_id:
            raise BizError(ErrorCode.FORBIDDEN, "无权访问该会话")
        messages = db.scalars(
            select(AIMessage)
            .where(
                AIMessage.conversation_id == conversation_id,
                AIMessage.is_deleted.is_(False),
            )
            .order_by(AIMessage.created_at, AIMessage.id)
        ).all()
        return {
            "id": conversation.id,
            "title": conversation.title,
            "items": [
                {
                    "message_id": row.id,
                    "role": row.role,
                    "content": row.content,
                    "status": row.status,
                    "error_type": row.error_type,
                    "request_id": row.request_id,
                    "created_at": row.created_at,
                }
                for row in messages
            ],
        }

    @staticmethod
    def delete_conversation(
        db: Session,
        user_id: int,
        conversation_id: int,
        purge_request_id: str,
    ) -> dict[str, Any]:
        conversation = db.get(AIConversation, conversation_id)
        if conversation is None or conversation.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "会话不存在")
        if conversation.user_id != user_id:
            raise BizError(ErrorCode.FORBIDDEN, "无权访问该会话")
        task = TaskService.enqueue(
            db,
            "purge_conversation",
            {
                "user_id": user_id,
                "conversation_ids": [conversation_id],
                "scope": "conversation",
            },
            idem_key=f"purge:{purge_request_id}",
        )
        return {"purged_task_id": task.id, "status": task.status}

    @staticmethod
    def admin_list_conversations(
        db: Session,
        page: int,
        page_size: int,
        user_id: int | None,
        allowed_classes: set[str] | None = None,
    ) -> dict[str, Any]:
        conditions = [AIConversation.is_deleted.is_(False)]
        if user_id is not None:
            conditions.append(AIConversation.user_id == user_id)
        if allowed_classes is not None:
            from app.models.user import User

            conditions.append(
                AIConversation.user_id.in_(
                    select(User.id).where(User.class_name.in_(allowed_classes))
                )
            )
        total = db.scalar(select(func.count(AIConversation.id)).where(*conditions)) or 0
        rows = db.scalars(
            select(AIConversation)
            .where(*conditions)
            .order_by(AIConversation.last_message_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": row.id,
                    "user_id": row.user_id,
                    "title": row.title,
                    "last_message_at": row.last_message_at,
                    "message_count": row.message_count,
                }
                for row in rows
            ],
        }
