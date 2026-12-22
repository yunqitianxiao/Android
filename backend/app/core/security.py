"""密码、JWT 与密钥加密的唯一实现位置。

JWT 中额外携带密码哈希指纹，改密后旧 Token 即使未过期也会因指纹不匹配被拒绝。
该做法无需新增 Token 黑名单表，满足 32 张物理表边界，同时实现 LLD 的“旧 Token
立即失效”。API Key 使用 Fernet 可逆加密，密钥只从配置进入内存。
"""

from __future__ import annotations

import base64
import hashlib
import re
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.errors import BizError, ErrorCode


PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d)[A-Za-z\d!@#$%^&*_\-]{8,20}$")
STUDENT_ID_RE = re.compile(r"^\d{8,12}$")
DEFAULT_STUDENT_PASSWORD = "123456"


def hash_password(password: str) -> str:
    """bcrypt 自带随机 salt，相同明文每次哈希结果不同，数据库不保存可逆值。"""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    """统一捕获格式错误的哈希，避免把内部异常暴露成账号是否存在的信息差异。"""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def ensure_password_complexity(password: str) -> None:
    """复杂度必须由后端独立执行，不能把安全边界交给页面校验。"""
    if not PASSWORD_RE.fullmatch(password):
        raise BizError(
            ErrorCode.PASSWORD_COMPLEXITY,
            "密码需为 8—20 位且同时包含字母和数字",
        )


def password_fingerprint(password_hash: str) -> str:
    """只取不可逆哈希的摘要，用于 Token 失效判断而非还原密码。"""
    return hashlib.sha256(password_hash.encode("utf-8")).hexdigest()[:24]


def create_access_token(
    *,
    subject_id: int,
    role: str,
    password_hash: str,
    password_changed: bool,
    student_id: str | None = None,
) -> tuple[str, int]:
    """签发学生或教师 Token；两种角色有效期不同，由配置显式控制。"""
    settings = get_settings()
    expires_in = (
        settings.jwt_expire_student if role == "student" else settings.jwt_expire_admin
    )
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(subject_id),
        "role": role,
        "student_id": student_id,
        "password_changed": bool(password_changed),
        "pwdv": password_fingerprint(password_hash),
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")
    return token, expires_in


def decode_access_token(token: str) -> dict[str, Any]:
    """所有 JWT 错误统一映射为 40102，避免向客户端泄露具体校验失败原因。"""
    try:
        return jwt.decode(
            token,
            get_settings().jwt_secret,
            algorithms=["HS256"],
            options={"require": ["sub", "role", "exp", "iat", "pwdv"]},
        )
    except jwt.PyJWTError as exc:
        raise BizError(ErrorCode.TOKEN_INVALID, "登录已过期，请重新登录") from exc


def _fernet() -> Fernet:
    """优先使用独立 Fernet Key；未配置时从开发 JWT 密钥派生以便本地启动。

    生产环境配置校验会强制要求独立密钥，避免两个安全域共享同一秘密。
    """
    raw_key = get_settings().api_key_encryption_key.strip()
    if raw_key:
        try:
            return Fernet(raw_key.encode("utf-8"))
        except (ValueError, TypeError) as exc:
            raise RuntimeError("API_KEY_ENCRYPTION_KEY is not a valid Fernet key") from exc
    derived = hashlib.sha256(get_settings().jwt_secret.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(derived))


def encrypt_secret(plaintext: str) -> str:
    """API Key 只能以密文进入数据库；调用方不得把明文写入日志或对象 repr。"""
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_secret(ciphertext: str) -> str:
    """仅在 AI 调用的短生命周期内解密；异常信息也不包含密钥或密文。"""
    try:
        return _fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError, TypeError) as exc:
        raise BizError(ErrorCode.AI_UNAVAILABLE, "AI 服务密钥无法解密") from exc


def mask_secret(secret: str) -> str:
    """后台只展示后四位，短密钥则完全隐藏。"""
    if not secret:
        return ""
    if len(secret) <= 4:
        return "*" * len(secret)
    return "*" * (len(secret) - 4) + secret[-4:]
