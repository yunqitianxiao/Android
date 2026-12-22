"""严格复刻 LLD 7.4 的业务错误码。

禁止在此文件新增码段；文档没有定义的参数错误会复用最接近的既有码，并把具体字段
写入 message，保证前端仍可按既有码表处理。
"""

from __future__ import annotations

from typing import Any


class ErrorCode:
    SUCCESS = 200
    STUDENT_ID_INVALID = 40001
    FILE_INVALID = 40002
    REVIEW_SCORE_INVALID = 40003
    REVIEW_COMMENT_SHORT = 40004
    REVIEW_WORKS_INSUFFICIENT = 40005
    PASSWORD_COMPLEXITY = 40006
    TEXT_TOO_LONG = 40007
    PASSWORD_MISMATCH = 40008
    PURGE_SCOPE_INVALID = 40009
    APPEAL_REASON_INVALID = 40010
    AI_CONFIG_INVALID = 40011
    LOGIN_FAILED = 40101
    TOKEN_INVALID = 40102
    ACCOUNT_DISABLED = 40103
    PASSWORD_CHANGE_REQUIRED = 40104
    RESET_IDENTITY_MISMATCH = 40105
    FORBIDDEN = 40301
    COURSE_SCOPE_FORBIDDEN = 40302
    NOT_FOUND = 40401
    TASK_CLOSED = 40901
    SUBMIT_LIMIT = 40902
    REVIEW_CLOSED = 40903
    REVIEW_DUPLICATE = 40904
    DRAFT_CONFLICT = 40905
    IDEMPOTENCY_CONFLICT = 40906
    TASK_IN_PROGRESS = 40907
    APPEAL_DUPLICATE = 40908
    IMPORT_DUPLICATE = 40909
    TASK_NOT_DEAD = 40910
    RATE_LIMITED = 42901
    AI_UNAVAILABLE = 50201
    AI_TIMEOUT = 50202
    INTERNAL_ERROR = 50000


class BizError(Exception):
    """携带业务码和可选 data 的受控异常，由全局处理器转成 HTTP 200 响应。"""

    def __init__(self, code: int, message: str, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data
