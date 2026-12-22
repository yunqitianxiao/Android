"""草稿保存最小实现；文本和附件独立校验，client_version 控制乐观锁。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BizError, ErrorCode
from app.database.base import now_cn
from app.models.creation_work import CreationWork
from app.models.draft_snapshot import DraftSnapshot


class DraftService:
    @staticmethod
    def autosave(
        db: Session,
        *,
        biz_type: str,
        biz_id: int,
        editor_id: int,
        editor_role: str,
        content: str | None,
        file_ids: list[int] | None,
        client_version: int,
    ) -> dict[str, Any]:
        normalized = (content or "").strip()
        if len(normalized) > 2000:
            raise BizError(ErrorCode.TEXT_TOO_LONG, "正文最多 2000 字")
        if len(file_ids or []) > 5:
            raise BizError(ErrorCode.FILE_INVALID, "附件数量超出上限")
        row = db.scalar(
            select(DraftSnapshot).where(
                DraftSnapshot.biz_type == biz_type,
                DraftSnapshot.biz_id == biz_id,
                DraftSnapshot.editor_id == editor_id,
            )
        )
        if row and client_version == row.client_version:
            # 同一版本重发是网络层幂等，不应被误判为冲突。
            return {
                "draft_id": row.id,
                "client_version": row.client_version,
                "text_length": row.text_length,
                "saved_at": row.saved_at,
            }
        if row and client_version != row.client_version + 1:
            raise BizError(ErrorCode.DRAFT_CONFLICT, "草稿版本冲突，请刷新后重试")
        if row is None:
            row = DraftSnapshot(
                biz_type=biz_type,
                biz_id=biz_id,
                editor_id=editor_id,
                editor_role=editor_role,
                client_version=client_version,
                content=normalized,
                file_ids=file_ids or [],
                text_length=len(normalized),
                saved_at=now_cn(),
            )
            db.add(row)
        else:
            row.client_version = client_version
            row.content = normalized
            row.file_ids = file_ids or []
            row.text_length = len(normalized)
            row.saved_at = now_cn()
        db.flush()
        if biz_type == "creation_work":
            work = db.get(CreationWork, biz_id)
            if work and work.user_id == editor_id:
                work.latest_draft_id = row.id
        db.commit()
        return {
            "draft_id": row.id,
            "client_version": row.client_version,
            "text_length": row.text_length,
            "saved_at": row.saved_at,
        }
