"""认证与找回密码请求模型。"""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    student_id: str = Field(pattern=r"^\d{8,12}$")
    password: str = Field(min_length=6, max_length=20)


class AdminLoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=6, max_length=20)


class ChangePasswordRequest(BaseModel):
    old_password: str = Field(min_length=6, max_length=20)
    new_password: str = Field(min_length=1, max_length=20)
    confirm_password: str = Field(min_length=1, max_length=20)
    client_token: UUID
    mode: Literal["first", "normal"] = "normal"


class ForgotPasswordRequest(BaseModel):
    student_id: str = Field(pattern=r"^\d{8,12}$")
    name: str = Field(min_length=1, max_length=64)
    class_name: str = Field(min_length=1, max_length=64)
