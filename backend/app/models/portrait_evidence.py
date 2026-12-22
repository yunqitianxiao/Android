"""可追溯的画像证据；message_id 强制外键防止模型编造不存在的证据。"""

from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class PortraitEvidence(Base, TimestampMixin):
    __tablename__ = "portrait_evidence"
    __table_args__ = (
        Index("idx_portrait_dim", "portrait_id", "dimension_key"),
        Index("idx_message", "message_id"),
    )

    id: Mapped[int] = pk_column()
    portrait_id: Mapped[int] = mapped_column(
        ForeignKey("user_portrait.id"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    dimension_key: Mapped[str] = mapped_column(String(48), nullable=False)
    conversation_id: Mapped[int] = mapped_column(
        ForeignKey("ai_conversation.id"), nullable=False
    )
    message_id: Mapped[int] = mapped_column(
        ForeignKey("ai_message.id"), nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    anchor_level: Mapped[str] = mapped_column(String(8), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
