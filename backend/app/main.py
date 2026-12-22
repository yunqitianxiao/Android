"""FastAPI 应用入口。

统一响应、异常处理、请求追踪与 CORS 均在此注册。日志只包含请求标识、方法、路径、
耗时和业务码，不记录请求体、Authorization、API Key 或对话正文。
"""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1 import ai, assessments, auth, courses, creations, files, materials, portrait, reviews
from app.api.v1.admin import router as admin_router
from app.core.config import get_settings
from app.core.errors import BizError, ErrorCode
from app.core.response import failure, request_id_of
from app.services.ai_gateway import AIGatewayError


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("xiaoxin")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """只准备本地目录，不自动建表；生产结构由 schema.sql 显式管理。"""
    get_settings().upload_dir.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="小新平台 API",
    version="3.1.0",
    openapi_url="/api/v1/openapi.json",
    lifespan=lifespan,
)
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    """AI 使用 X-Request-Id；其他请求自动生成，响应头与 body 保持一致。"""
    supplied = request.headers.get("X-Request-Id", "")
    request_id = supplied if 0 < len(supplied) <= 128 else str(uuid.uuid4())
    request.state.request_id = request_id
    started = time.monotonic()
    response = await call_next(request)
    response.headers["X-Request-Id"] = request_id
    duration_ms = int((time.monotonic() - started) * 1000)
    logger.info(
        "request_completed method=%s path=%s request_id=%s duration_ms=%s status=%s",
        request.method,
        request.url.path,
        request_id,
        duration_ms,
        response.status_code,
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(BizError)
async def biz_error_handler(request: Request, exc: BizError):
    return JSONResponse(
        status_code=200,
        content=failure(
            exc.code, exc.message, exc.data, request_id_of(request)
        ),
        headers={"X-Request-Id": request_id_of(request)},
    )


@app.exception_handler(AIGatewayError)
async def ai_gateway_error_handler(request: Request, exc: AIGatewayError):
    return JSONResponse(
        status_code=200,
        content=failure(exc.code, exc.message, None, request_id_of(request)),
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """不回传 Pydantic error 的 input，防止非法 API Key 被响应或日志带出。"""
    details = []
    for error in exc.errors():
        location = ".".join(str(part) for part in error.get("loc", ()))
        details.append(f"{location}: {error.get('msg', 'invalid value')}")
    return JSONResponse(
        status_code=200,
        content=failure(
            ErrorCode.STUDENT_ID_INVALID,
            "参数校验失败：" + "; ".join(details)[:500],
            None,
            request_id_of(request),
        ),
    )


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    if exc.status_code in {401, 403}:
        code = ErrorCode.TOKEN_INVALID
        message = "登录已过期，请重新登录"
    else:
        code = ErrorCode.NOT_FOUND
        message = "内容不存在或已删除"
    return JSONResponse(
        status_code=200,
        content=failure(code, message, None, request_id_of(request)),
    )


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(request: Request, _exc: SQLAlchemyError):
    # 数据库异常文本可能包含 SQL 参数，这里只记录类别，不记录异常字符串。
    logger.error(
        "database_error request_id=%s", request_id_of(request)
    )
    return JSONResponse(
        status_code=200,
        content=failure(
            ErrorCode.INTERNAL_ERROR,
            "系统繁忙，请稍后重试",
            None,
            request_id_of(request),
        ),
    )


@app.exception_handler(Exception)
async def unknown_error_handler(request: Request, _exc: Exception):
    # 未知异常同样只记录类型级别的通用信息，禁止堆栈中的敏感值进入客户端。
    logger.error(
        "unhandled_error request_id=%s", request_id_of(request)
    )
    return JSONResponse(
        status_code=200,
        content=failure(
            ErrorCode.INTERNAL_ERROR,
            "系统繁忙，请稍后重试",
            None,
            request_id_of(request),
        ),
    )


for module in (
    auth,
    ai,
    portrait,
    courses,
    materials,
    assessments,
    creations,
    reviews,
    files,
):
    app.include_router(module.router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
