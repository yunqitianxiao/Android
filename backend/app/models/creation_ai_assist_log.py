"""AI 辅助只记录类型和次数，不保存生成正文，也不进入画像。"""

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class CreationAIAssistLog(Base, TimestampMixin):
    __tablename__ = "creation_ai_assist_log"

    id: Mapped[int] = pk_column()
    work_id: Mapped[int] = mapped_column(ForeignKey("creation_work.id"), nullable=False)
    work_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("creation_work_version.id"), nullable=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False)
    assist_type: Mapped[str] = mapped_column(String(32), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    assist_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
