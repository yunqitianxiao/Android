"""集中读取环境变量，避免业务代码散落配置常量。

配置对象在进程内保持不可变语义：服务读取值后不会修改它。这样 Worker、Web 和测试
可以显式替换环境，而不会因为模块内缓存产生环境串扰。路径类配置统一相对 backend/
解析，确保从不同工作目录启动时仍能找到同一个 skill 与 uploads。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """应用配置。

    `.env` 只保存运行环境参数，API Key 不进入环境文件，而是按需求写入数据库密文。
    默认值仅保证本地开发可启动；生产环境会拒绝示例 JWT 密钥。
    """

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    database_url: str = "sqlite+pysqlite:///./.runtime/app.db"
    jwt_secret: str = "development-only-secret-change-before-production"
    jwt_expire_student: int = 604800
    jwt_expire_admin: int = 28800
    api_key_encryption_key: str = ""
    upload_dir: Path = Path("uploads")
    max_upload_mb: int = 50
    skill_path: Path = Path("skills/xiaoxin/skill.md")
    worker_poll_interval: float = 5.0
    worker_lease_seconds: int = 60
    worker_heartbeat_seconds: int = 10
    task_max_retry: int = 3
    idempotency_ttl: int = 86400
    # NoDecode 阻止 pydantic-settings 在字段验证器之前强行按 JSON 解析，
    # 这样 .env 里逗号分隔的 CORS_ORIGINS 才能交给下面的 split_cors_origins 处理。
    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://127.0.0.1:5173", "http://localhost:5173"]
    )
    environment: str = "development"
    sql_echo: bool = False

    @field_validator("upload_dir", "skill_path", mode="before")
    @classmethod
    def resolve_project_path(cls, value: str | Path) -> Path:
        """将相对路径固定到 backend/，防止服务从仓库根目录启动时读写错位置。"""
        path = Path(value)
        return path if path.is_absolute() else (BACKEND_DIR / path).resolve()

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_cors_origins(cls, value: str | list[str]) -> list[str]:
        """环境变量天然是字符串，这里转成 CORS 中间件可直接消费的列表。"""
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        """上线时禁止沿用开发默认值，减少因部署遗漏造成的签名密钥泄露。"""
        if self.environment.lower() == "production":
            if self.jwt_secret.startswith("development-only"):
                raise ValueError("production requires a non-default JWT_SECRET")
            if not self.api_key_encryption_key:
                raise ValueError("production requires API_KEY_ENCRYPTION_KEY")
        return self


@lru_cache
def get_settings() -> Settings:
    """默认进程只解析一次环境，避免每个请求重复读取磁盘上的 .env。"""
    return Settings()


settings = get_settings()
