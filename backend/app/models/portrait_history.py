"""画像历史快照；删除联动必须同步改写 snapshot 并置 sanitized=1。"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, now_cn, pk_column


class PortraitHistory(Base):
    __tablename__ = "portrait_history"
    __table_args__ = (
        UniqueConstraint("user_id", "version", name="uk_portrait_version"),
        Index("idx_user_version", "user_id", "version"),
    )

    id: Mapped[int] = pk_column()
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    change_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    corrected_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_user.id"), nullable=True
    )
    reviewed_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_user.id"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sanitized: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_cn
    )
