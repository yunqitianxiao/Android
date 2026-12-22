"""AI 配置表；api_key_ciphertext 是 Fernet 密文，字段本身不进入任何响应 DTO。"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class AIConfig(Base, TimestampMixin):
    __tablename__ = "ai_config"

    id: Mapped[int] = pk_column()
    config_key: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    api_key_ciphertext: Mapped[str | None] = mapped_column(Text, nullable=True)
    base_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    model_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="inactive")
    config_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    tested_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_user.id"), nullable=True
    )
