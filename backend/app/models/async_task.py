"""持久化异步任务；租约字段支持崩溃回收，idem_key 阻止重复入队。"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, now_cn, pk_column


class AsyncTask(Base, TimestampMixin):
    __tablename__ = "async_task"
    __table_args__ = (Index("idx_claim", "status", "run_after", "lease_until"),)

    id: Mapped[int] = pk_column()
    task_type: Mapped[str] = mapped_column(String(48), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    idem_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_retry: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    worker_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(512), nullable=True)
    run_after: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=now_cn
    )
