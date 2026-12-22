"""角色表：V3.1 只允许 student 与 teacher 两个角色。"""

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class Role(Base, TimestampMixin):
    __tablename__ = "role"

    id: Mapped[int] = pk_column()
    role_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    role_name: Mapped[str] = mapped_column(String(64), nullable=False)
    permission_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
