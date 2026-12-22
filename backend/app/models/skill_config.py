"""Skill 每次发布保留独立行；is_active 只允许一个有效版本。"""

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class SkillConfig(Base, TimestampMixin):
    __tablename__ = "skill_config"
    __table_args__ = (
        UniqueConstraint("skill_name", "version", name="uk_skill_version"),
    )

    id: Mapped[int] = pk_column()
    skill_name: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(64), nullable=False)
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_user.id"), nullable=True
    )
