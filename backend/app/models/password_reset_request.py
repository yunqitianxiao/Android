"""找回密码申请；即使身份不匹配也落库，以统一受理响应防止学号枚举。"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class PasswordResetRequest(Base, TimestampMixin):
    __tablename__ = "password_reset_request"
    __table_args__ = (Index("idx_status_time", "status", "created_at"),)

    id: Mapped[int] = pk_column()
    student_id: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    class_name: Mapped[str] = mapped_column(String(64), nullable=False)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    handled_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_user.id"), nullable=True
    )
    handled_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    handle_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    request_ip_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
