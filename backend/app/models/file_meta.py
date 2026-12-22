"""文件元数据；stored_path 只保存相对路径，下载统一走鉴权接口。"""

from sqlalchemy import BigInteger, Boolean, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin, pk_column


class FileMeta(Base, TimestampMixin):
    __tablename__ = "file_meta"
    __table_args__ = (Index("idx_biz_ref", "biz_ref_type", "biz_ref_id"),)

    id: Mapped[int] = pk_column()
    biz_type: Mapped[str] = mapped_column(String(32), nullable=False)
    biz_ref_type: Mapped[str] = mapped_column(String(32), nullable=False)
    biz_ref_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # uploaded_by 同时可能指向学生或教师，文档没有可承载双角色外键的列，
    # 因此在服务层校验账号存在，避免错误地强制成 user 外键。
    uploaded_by: Mapped[int] = mapped_column(BigInteger, nullable=False)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
