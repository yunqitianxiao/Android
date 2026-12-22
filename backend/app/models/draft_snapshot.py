"""草稿当前行；正文与附件校验互不耦合，附件只保存 file_id 引用。"""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, now_cn, pk_column


class DraftSnapshot(Base):
    __tablename__ = "draft_snapshot"
    __table_args__ = (
        UniqueConstraint(
            "biz_type", "biz_id", "editor_id", name="uk_biz_editor"
        ),
    )

    id: Mapped[int] = pk_column()
    biz_type: Mapped[str] = mapped_column(String(32), nullable=False)
    biz_id: Mapped[int] = mapped_column(Integer, nullable=False)
    # 学生作品与教师课程草稿共用该表，editor_id 是双角色逻辑引用。
    editor_id: Mapped[int] = mapped_column(Integer, nullable=False)
    editor_role: Mapped[str] = mapped_column(String(16), nullable=False)
    client_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_ids: Mapped[list[int] | None] = mapped_column(JSON, nullable=True)
    text_length: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    saved_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_cn
    )
