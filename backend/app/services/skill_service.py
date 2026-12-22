"""Skill 装载、评分锚点解析与热重载。

进程内只缓存解析结果，不缓存用户数据。每次 current() 检查文件 mtime，教师直接修改
skill.md 或后台发布新版本后都会自动失效缓存；后台发布同时把版本元数据写入
skill_config，便于画像历史追溯 rubric_version。
"""

from __future__ import annotations

import hashlib
import os
import re
import threading
from pathlib import Path
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import BizError, ErrorCode
from app.models.skill_config import SkillConfig
from app.services.auth_service import audit


DIMENSION_KEYS = (
    "information_acquisition",
    "information_identification",
    "media_cognition",
    "content_comprehension",
    "media_ethics",
)
DEFAULT_LEVELS = {"L1": 30, "L2": 50, "L3": 70, "L4": 90}


class SkillService:
    _lock = threading.RLock()
    _content: str | None = None
    _mtime_ns: int | None = None
    _checksum: str = ""
    _rubric_version: str = "rubric-default"
    _rubric: dict[str, Any] = {}

    @classmethod
    def parse_rubric(cls, content: str) -> dict[str, Any]:
        """解析稳定、可审计的 Markdown 锚点，而不是让模型自行解释评分。"""
        version_match = re.search(
            r"(?im)^rubric-version\s*:\s*([A-Za-z0-9._:-]+)\s*$", content
        )
        rubric_version = (
            version_match.group(1) if version_match else "rubric-default"
        )
        dimensions: dict[str, dict[str, int]] = {}
        current: str | None = None
        for line in content.splitlines():
            dim_match = re.match(r"^维度[：:]\s*([a-z_]+)\s*$", line.strip())
            if dim_match:
                current = dim_match.group(1)
                dimensions[current] = {}
                continue
            if current:
                level_match = re.search(
                    r"\b(L[1-4])\b.*?(?:基准分|base)\s*[：:]?\s*(\d{1,3})",
                    line,
                    re.IGNORECASE,
                )
                if level_match:
                    score = max(0, min(100, int(level_match.group(2))))
                    dimensions[current][level_match.group(1).upper()] = score
        for key in DIMENSION_KEYS:
            dimensions.setdefault(key, dict(DEFAULT_LEVELS))
            for level, score in DEFAULT_LEVELS.items():
                dimensions[key].setdefault(level, score)
        min_evidence_match = re.search(
            r"(?:证据少于|有效证据\\s*<)\s*(\d+)\s*条", content
        )
        min_evidence = int(min_evidence_match.group(1)) if min_evidence_match else 2
        return {
            "version": rubric_version,
            "dimensions": dimensions,
            "min_evidence": max(1, min_evidence),
        }

    @classmethod
    def _load_from_disk(cls, force: bool = False) -> None:
        path = get_settings().skill_path
        if not path.exists():
            raise RuntimeError(f"skill file does not exist: {path}")
        stat = path.stat()
        with cls._lock:
            if not force and cls._mtime_ns == stat.st_mtime_ns and cls._content:
                return
            content = path.read_text(encoding="utf-8")
            cls._content = content
            cls._mtime_ns = stat.st_mtime_ns
            cls._checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()
            cls._rubric = cls.parse_rubric(content)
            cls._rubric_version = cls._rubric["version"]

    @classmethod
    def current(cls) -> str:
        cls._load_from_disk(force=False)
        return cls._content or ""

    @classmethod
    def reload(cls) -> dict[str, Any]:
        cls._load_from_disk(force=True)
        return cls.metadata()

    @classmethod
    def scoring_rubric(cls) -> dict[str, Any]:
        cls.current()
        return cls._rubric

    @classmethod
    def metadata(cls) -> dict[str, Any]:
        cls.current()
        return {
            "skill_name": "xiaoxin",
            "file_path": str(get_settings().skill_path),
            "checksum": cls._checksum,
            "rubric_version": cls._rubric_version,
        }

    @classmethod
    def list_versions(cls, db: Session) -> list[dict[str, Any]]:
        rows = db.scalars(
            select(SkillConfig)
            .where(SkillConfig.skill_name == "xiaoxin")
            .order_by(SkillConfig.version.desc())
        ).all()
        return [
            {
                "id": row.id,
                "version": row.version,
                "rubric_version": row.rubric_version,
                "checksum": row.checksum,
                "is_active": bool(row.is_active),
                "created_at": row.created_at,
            }
            for row in rows
        ]

    @classmethod
    def publish(
        cls,
        db: Session,
        teacher_id: int,
        content: str,
        rubric_version: str,
        client_token: str,
    ) -> dict[str, Any]:
        """文件替换使用同目录临时文件；commit 失败时恢复旧内容避免版本漂移。"""
        for key in DIMENSION_KEYS:
            if not re.search(rf"(?m)^维度[：:]\s*{re.escape(key)}\s*$", content):
                raise BizError(
                    ErrorCode.INTERNAL_ERROR,
                    f"Skill 缺少画像维度锚点：{key}",
                )
        rubric = cls.parse_rubric(content)
        path = get_settings().skill_path
        old_content = path.read_text(encoding="utf-8") if path.exists() else ""
        latest_version = db.scalar(
            select(SkillConfig.version)
            .where(SkillConfig.skill_name == "xiaoxin")
            .order_by(SkillConfig.version.desc())
            .limit(1)
        ) or 0
        new_version = int(latest_version) + 1
        checksum = hashlib.sha256(content.encode("utf-8")).hexdigest()
        temp_path = path.with_name(f".{path.name}.{new_version}.tmp")
        temp_path.write_text(content, encoding="utf-8")
        try:
            db.execute(
                update(SkillConfig)
                .where(SkillConfig.skill_name == "xiaoxin")
                .values(is_active=False)
            )
            row = SkillConfig(
                skill_name="xiaoxin",
                version=new_version,
                file_path=str(path),
                rubric_version=rubric_version,
                checksum=checksum,
                content=content,
                is_active=True,
                updated_by=teacher_id,
            )
            db.add(row)
            os.replace(temp_path, path)
            db.flush()
            audit(
                db,
                operator_id=teacher_id,
                operator_role="teacher",
                action="publish_skill",
                target_type="skill_config",
                target_id=row.id,
                detail={
                    "version": new_version,
                    "rubric_version": rubric_version,
                    "checksum": checksum,
                },
                request_id=f"skill:{teacher_id}:{client_token}",
            )
            db.commit()
        except Exception:
            db.rollback()
            if path.exists():
                path.write_text(old_content, encoding="utf-8")
            if temp_path.exists():
                temp_path.unlink()
            raise
        return {**cls.reload(), "version": new_version}
