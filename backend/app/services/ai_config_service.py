"""AI 配置与连接测试；密钥只以密文持久化。"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BizError, ErrorCode
from app.core.security import decrypt_secret, encrypt_secret, mask_secret
from app.database.base import now_cn
from app.models.ai_config import AIConfig
from app.services.ai_gateway import AIGateway
from app.services.auth_service import audit


class AIConfigService:
    @staticmethod
    def active_config(db: Session) -> AIConfig | None:
        """聊天只允许使用 active 配置；inactive/error 走 50201 降级。"""
        return db.scalar(select(AIConfig).where(AIConfig.status == "active"))

    @staticmethod
    def status(db: Session) -> dict[str, Any]:
        row = db.scalar(select(AIConfig).where(AIConfig.config_key == "default"))
        if row is None:
            return {
                "status": "inactive",
                "base_url": None,
                "model_name": None,
                "config_version": 0,
                "key_mask": "",
            }
        key_mask = ""
        if row.api_key_ciphertext:
            # 解密仅用于生成掩码，函数返回前明文立即失去引用。
            key_mask = mask_secret(decrypt_secret(row.api_key_ciphertext))
        return {
            "status": row.status,
            "base_url": row.base_url,
            "model_name": row.model_name,
            "config_version": row.config_version,
            "key_mask": key_mask,
            "tested_at": row.tested_at,
        }

    @staticmethod
    def save_and_test(
        db: Session,
        teacher_id: int,
        api_key: str,
        base_url: str,
        model_name: str,
        client_token: str,
    ) -> dict[str, Any]:
        row = db.scalar(select(AIConfig).where(AIConfig.config_key == "default"))
        if row is None:
            row = AIConfig(config_key="default", status="inactive", config_version=1)
            db.add(row)
        row.api_key_ciphertext = encrypt_secret(api_key)
        row.base_url = base_url.rstrip("/")
        row.model_name = model_name
        row.config_version = (row.config_version or 0) + 1
        row.updated_by = teacher_id
        row.tested_at = now_cn()
        passed = AIGateway.test_connection(row)
        row.status = "active" if passed else "error"
        result = {
            "test_result": "success" if passed else "error",
            "status": row.status,
            "key_mask": mask_secret(api_key),
            "config_version": row.config_version,
        }
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="update_ai_config",
            target_type="ai_config",
            target_id=row.id,
            detail={
                "status": row.status,
                "base_url": row.base_url,
                "model_name": row.model_name,
                "config_version": row.config_version,
            },
            request_id=f"ai_config:{teacher_id}:{client_token}",
        )
        db.commit()
        return result

    @staticmethod
    def test_saved(db: Session, teacher_id: int) -> dict[str, Any]:
        row = db.scalar(select(AIConfig).where(AIConfig.config_key == "default"))
        if row is None or not row.api_key_ciphertext:
            raise BizError(ErrorCode.AI_CONFIG_INVALID, "请先配置 API Key")
        passed = AIGateway.test_connection(row)
        row.status = "active" if passed else "error"
        row.tested_at = now_cn()
        audit(
            db,
            operator_id=teacher_id,
            operator_role="teacher",
            action="test_ai_connection",
            target_type="ai_config",
            target_id=row.id,
            detail={"test_result": "success" if passed else "error"},
        )
        db.commit()
        return {"test_result": "success" if passed else "error", "status": row.status}
