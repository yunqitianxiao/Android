"""敏感操作审计；detail_json 入库前必须剔除密码、API Key、对话和文件正文。"""

from typing import Any

from sqlalchemy import JSON, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class OperationLog(Base, TimestampMixin):
    __tablename__ = "operation_log"
    __table_args__ = (Index("idx_operator_time", "operator_id", "created_at"),)

    id: Mapped[int] = pk_column()
    operator_id: Mapped[int | None] = mapped_column(String(64), nullable=True)
    operator_role: Mapped[str] = mapped_column(String(16), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    detail_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
