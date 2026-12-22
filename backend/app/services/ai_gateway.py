"""大模型 API 的唯一出口。

网关不接触数据库，只接收含密文配置的对象并在内存中解密。错误被归类为固定
error_type，供消息状态机持久化。日志只记录模型名、耗时和类别，从不输出请求头、
密钥或完整提示。
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx

from app.core.errors import BizError, ErrorCode
from app.core.security import decrypt_secret
from app.models.ai_config import AIConfig


class AIGatewayError(Exception):
    def __init__(self, code: int, error_type: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.error_type = error_type
        self.message = message


class AIGateway:
    @staticmethod
    def _endpoint(base_url: str, suffix: str) -> str:
        """兼容服务商给出根地址或完整 /chat/completions 地址两种配置。"""
        base = base_url.rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return f"{base}/{suffix.lstrip('/')}"

    @staticmethod
    def _post_chat(
        config: AIConfig,
        messages: list[dict[str, str]],
        timeout: float,
    ) -> dict[str, Any]:
        """单次 HTTP 调用，不在这里重试，以便整次请求复用同一超时预算。"""
        if not config.api_key_ciphertext or not config.base_url or not config.model_name:
            raise AIGatewayError(
                ErrorCode.AI_UNAVAILABLE, "key_invalid", "AI 服务尚未配置"
            )
        try:
            api_key = decrypt_secret(config.api_key_ciphertext)
        except BizError as exc:
            # 解密失败与无效 Key 对调用方是同一降级语义，且异常不得携带密文。
            raise AIGatewayError(
                ErrorCode.AI_UNAVAILABLE, "key_invalid", "AI 服务密钥无效"
            ) from exc
        url = AIGateway._endpoint(config.base_url, "chat/completions")
        try:
            response = httpx.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": config.model_name,
                    "messages": messages,
                    "temperature": 0.2,
                },
                timeout=timeout,
            )
        except httpx.TimeoutException as exc:
            raise AIGatewayError(
                ErrorCode.AI_TIMEOUT, "timeout", "AI 服务响应超时"
            ) from exc
        except httpx.HTTPError as exc:
            raise AIGatewayError(
                ErrorCode.AI_UNAVAILABLE, "network", "AI 服务网络异常"
            ) from exc
        if response.status_code in {401, 403}:
            raise AIGatewayError(
                ErrorCode.AI_UNAVAILABLE, "key_invalid", "AI 服务密钥无效"
            )
        if response.status_code >= 400:
            raise AIGatewayError(
                ErrorCode.AI_UNAVAILABLE, "network", "AI 服务调用失败"
            )
        try:
            payload = response.json()
            content = payload["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise AIGatewayError(
                ErrorCode.AI_UNAVAILABLE, "invalid_output", "AI 返回结构不合规"
            ) from exc
        if not isinstance(content, str) or not content.strip():
            raise AIGatewayError(
                ErrorCode.AI_UNAVAILABLE, "invalid_output", "AI 返回内容为空"
            )
        return {
            "content": content.strip(),
            "usage": payload.get("usage", {}).get("total_tokens"),
        }

    @classmethod
    def chat(
        cls,
        *,
        messages: list[dict[str, str]],
        skill: str,
        config: AIConfig,
        timeout: float = 30,
        retry: int = 1,
    ) -> dict[str, Any]:
        """系统 Skill 永远位于最高优先级，学生消息保持独立 role。"""
        full_messages = [{"role": "system", "content": skill}, *messages]
        last_error: AIGatewayError | None = None
        for attempt in range(retry + 1):
            started = time.monotonic()
            try:
                result = cls._post_chat(config, full_messages, timeout)
                result["duration_ms"] = int((time.monotonic() - started) * 1000)
                return result
            except AIGatewayError as exc:
                last_error = exc
                # 只有网络或超时在网关层安全重试一次；密钥与输出错误立即返回。
                if exc.error_type not in {"timeout", "network"} or attempt >= retry:
                    raise
        raise last_error or AIGatewayError(
            ErrorCode.AI_UNAVAILABLE, "network", "AI 服务调用失败"
        )

    @classmethod
    def extract_evidence(
        cls,
        *,
        messages: list[dict[str, str]],
        skill: str,
        config: AIConfig,
        timeout: float = 30,
        retry: int = 1,
    ) -> dict[str, Any]:
        """证据提取强制 JSON；Markdown 围栏在解析前剥离，其他杂质整体拒绝。"""
        instruction = (
            "\n\n现在执行画像证据提取。严格按 Skill 的 JSON 结构返回；"
            "只引用输入中真实存在的 message_id，不得输出 score 或 confidence。"
        )
        result = cls.chat(
            messages=messages,
            skill=skill + instruction,
            config=config,
            timeout=timeout,
            retry=retry,
        )
        content = result["content"].strip()
        fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", content, re.DOTALL)
        if fenced:
            content = fenced.group(1)
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            raise AIGatewayError(
                ErrorCode.AI_UNAVAILABLE,
                "invalid_output",
                "画像证据不是合法 JSON",
            ) from exc
        if not isinstance(parsed, dict):
            raise AIGatewayError(
                ErrorCode.AI_UNAVAILABLE,
                "invalid_output",
                "画像证据顶层必须是对象",
            )
        return parsed

    @staticmethod
    def test_connection(config: AIConfig, timeout: float = 8) -> bool:
        """连接测试只请求模型列表，不产生业务消息和画像副作用。"""
        if not config.api_key_ciphertext or not config.base_url:
            return False
        api_key = decrypt_secret(config.api_key_ciphertext)
        url = AIGateway._endpoint(config.base_url, "models")
        try:
            response = httpx.get(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=timeout,
            )
            return 200 <= response.status_code < 300
        except Exception:
            # 连接测试的异常不得带出请求头或密钥；调用方只看到 false。
            return False
