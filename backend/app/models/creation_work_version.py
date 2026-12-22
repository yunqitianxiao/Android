"""不可变作品版本；业务服务只允许 INSERT 和推进作品 current_version_id。"""

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, now_cn, pk_column


class CreationWorkVersion(Base):
    __tablename__ = "creation_work_version"
    __table_args__ = (
        UniqueConstraint("work_id", "version_no", name="uk_work_version"),
        Index("idx_work_version", "work_id", "version_no"),
    )

    id: Mapped[int] = pk_column()
    work_id: Mapped[int] = mapped_column(
        ForeignKey("creation_work.id"), nullable=False
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_id: Mapped[int | None] = mapped_column(ForeignKey("file_meta.id"), nullable=True)
    ai_declared: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_cn
    )
