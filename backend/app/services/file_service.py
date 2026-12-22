"""最小文件服务：白名单校验、重命名落盘、全员下载与审计。"""

from __future__ import annotations

import mimetypes
import uuid
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BizError, ErrorCode
from app.models.file_meta import FileMeta
from app.services.auth_service import audit


ALLOWED_EXTENSIONS = {
    "material": {"pdf", "doc", "docx", "ppt", "pptx", "png", "jpg", "jpeg"},
    "assessment": {"pdf", "doc", "docx", "ppt", "pptx", "zip"},
    "creation": {"pdf", "doc", "docx", "ppt", "pptx", "png", "jpg", "jpeg", "zip"},
    "avatar": {"png", "jpg", "jpeg"},
}


def _signature_matches(content: bytes, ext: str) -> bool:
    """用文件头补足客户端 MIME 可伪造的问题，不依赖外部 libmagic。"""
    signatures = {
        "pdf": lambda data: data.startswith(b"%PDF"),
        "png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
        "jpg": lambda data: data.startswith(b"\xff\xd8\xff"),
        "jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
        "doc": lambda data: data.startswith(b"\xd0\xcf\x11\xe0"),
        "ppt": lambda data: data.startswith(b"\xd0\xcf\x11\xe0"),
        "docx": lambda data: data.startswith(b"PK\x03\x04"),
        "pptx": lambda data: data.startswith(b"PK\x03\x04"),
        "zip": lambda data: data.startswith(b"PK\x03\x04"),
    }
    checker = signatures.get(ext)
    return bool(checker and checker(content))


class FileService:
    @staticmethod
    def save(
        db: Session,
        *,
        upload: UploadFile,
        biz_type: str,
        biz_ref_type: str,
        biz_ref_id: int,
        uploaded_by: int,
        client_token: str | None,
    ) -> dict[str, Any]:
        original = Path(upload.filename or "file").name
        ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
        if ext not in ALLOWED_EXTENSIONS.get(biz_type, set()):
            raise BizError(ErrorCode.FILE_INVALID, "文件格式不符合要求")
        content = upload.file.read()
        limit = get_settings().max_upload_mb * 1024 * 1024
        if len(content) > limit:
            raise BizError(ErrorCode.FILE_INVALID, "文件大小超过限制")
        if not _signature_matches(content, ext):
            raise BizError(ErrorCode.FILE_INVALID, "文件内容与扩展名不匹配")
        guessed, _ = mimetypes.guess_type(original)
        mime_type = upload.content_type or guessed or "application/octet-stream"
        root = get_settings().upload_dir
        target_dir = (root / biz_type / now_folder()).resolve()
        root_resolved = root.resolve()
        if root_resolved not in target_dir.parents and target_dir != root_resolved:
            raise BizError(ErrorCode.FILE_INVALID, "非法文件路径")
        target_dir.mkdir(parents=True, exist_ok=True)
        file_name = f"{uuid.uuid4().hex}.{ext}"
        target = target_dir / file_name
        target.write_bytes(content)
        row = FileMeta(
            biz_type=biz_type,
            biz_ref_type=biz_ref_type,
            biz_ref_id=biz_ref_id,
            original_name=original,
            stored_path=str(target.relative_to(root.resolve())).replace("\\", "/"),
            mime_type=mime_type,
            size_bytes=len(content),
            uploaded_by=uploaded_by,
        )
        db.add(row)
        db.flush()
        audit(
            db,
            operator_id=uploaded_by,
            operator_role="teacher",
            action="upload_file",
            target_type="file_meta",
            target_id=row.id,
            detail={"biz_type": biz_type, "biz_ref_type": biz_ref_type},
            request_id=client_token,
        )
        db.commit()
        return {
            "file_id": row.id,
            "original_name": row.original_name,
            "size_bytes": row.size_bytes,
            "mime_type": row.mime_type,
            "stored_path": row.stored_path,
        }

    @staticmethod
    def get_path(db: Session, file_id: int, user_id: int) -> tuple[FileMeta, Path]:
        row = db.get(FileMeta, file_id)
        if row is None or row.is_deleted:
            raise BizError(ErrorCode.NOT_FOUND, "文件不存在或已删除")
        root = get_settings().upload_dir.resolve()
        path = (root / row.stored_path).resolve()
        if path != root and root not in path.parents:
            raise BizError(ErrorCode.NOT_FOUND, "文件不存在或已删除")
        if not path.exists():
            raise BizError(ErrorCode.NOT_FOUND, "文件不存在或已删除")
        # 下载权限只要求登录与文件存在，不检查业务归属。
        audit(
            db,
            operator_id=user_id,
            operator_role="authenticated",
            action="download_file",
            target_type="file_meta",
            target_id=file_id,
        )
        db.commit()
        return row, path


def now_folder() -> str:
    from app.database.base import now_cn

    return now_cn().strftime("%Y%m")
