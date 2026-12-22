"""AI 会话聚合；last_message_at 支持按最近使用排序。"""

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, now_cn, pk_column


class AIConversation(Base, TimestampMixin):
    __tablename__ = "ai_conversation"
    __table_args__ = (Index("idx_user_time", "user_id", "last_message_at"),)

    id: Mapped[int] = pk_column()
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False, default="新会话")
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    message_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    def touch(self) -> None:
        """服务层消息落库后调用，避免每个接口各自维护 last_message_at。"""
        self.last_message_at = now_cn()
        self.message_count = (self.message_count or 0) + 1
