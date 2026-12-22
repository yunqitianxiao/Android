"""当前画像投影；完整历史另存 portrait_history，证据按维度落 portrait_evidence。"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class UserPortrait(Base, TimestampMixin):
    __tablename__ = "user_portrait"

    id: Mapped[int] = pk_column()
    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id"), nullable=False, unique=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    rubric_version: Mapped[str] = mapped_column(
        String(64), nullable=False, default="rubric-default"
    )
    dimensions: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    overall_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="insufficient"
    )
    evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_user.id"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
