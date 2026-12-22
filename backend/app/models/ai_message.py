"""AI 消息状态机。

同一请求需要 user(success) 与 assistant(pending) 两行，因此数据库唯一键必须包含
role。应用层先以该三元组锁定请求；重复请求命中同一组消息后不再调用模型。这保留了
LLD 的两行审计结构，同时提供用户要求的请求级幂等语义。
"""

from sqlalchemy import (
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class AIMessage(Base, TimestampMixin):
    __tablename__ = "ai_message"
    __table_args__ = (
        UniqueConstraint("user_id", "request_id", "role", name="uk_request"),
        Index("idx_conv_time", "conversation_id", "created_at"),
    )

    id: Mapped[int] = pk_column()
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("ai_conversation.id"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="success")
    error_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    retry_of: Mapped[int | None] = mapped_column(
        ForeignKey("ai_message.id"), nullable=True
    )
    token_usage: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
