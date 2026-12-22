"""API Key 配置与连接测试。"""

from fastapi import APIRouter, Request

from app.core.deps import DbSession, TeacherUser
from app.core.response import request_id_of, success
from app.schemas.admin import AIConfigRequest
from app.services.ai_config_service import AIConfigService


router = APIRouter(prefix="/ai", tags=["管理-AI配置"])


@router.get("/status")
def status(user: TeacherUser, request: Request, db: DbSession):
    return success(AIConfigService.status(db), request_id_of(request))


@router.post("/apikey")
def save_api_key(
    payload: AIConfigRequest,
    user: TeacherUser,
    request: Request,
    db: DbSession,
):
    # 该接口不记录请求体；响应只含密钥后四位掩码。
    data = AIConfigService.save_and_test(
        db,
        user.id,
        payload.api_key,
        str(payload.base_url),
        payload.model_name,
        str(payload.client_token),
    )
    return success(data, request_id_of(request))


@router.post("/test")
def test_connection(user: TeacherUser, request: Request, db: DbSession):
    return success(AIConfigService.test_saved(db, user.id), request_id_of(request))
