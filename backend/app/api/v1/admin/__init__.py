"""管理后台 Router 聚合。LLD 5.9 的所有组均挂载在 /api/v1/admin。"""

from fastapi import APIRouter

from app.api.v1.admin.ai_config import router as ai_router
from app.api.v1.admin.conversations import router as conversations_router
from app.api.v1.admin.courses import router as courses_router
from app.api.v1.admin.creations import router as creations_router
from app.api.v1.admin.dashboard import router as dashboard_router
from app.api.v1.admin.portraits import router as portraits_router
from app.api.v1.admin.reset_requests import router as reset_requests_router
from app.api.v1.admin.reviews import router as reviews_router
from app.api.v1.admin.skill import router as skill_router
from app.api.v1.admin.students import router as students_router
from app.api.v1.admin.tasks import router as tasks_router


router = APIRouter(prefix="/admin", tags=["管理后台"])
router.include_router(dashboard_router)
router.include_router(students_router)
router.include_router(reset_requests_router)
router.include_router(courses_router)
router.include_router(creations_router)
router.include_router(reviews_router)
router.include_router(conversations_router)
router.include_router(portraits_router)
router.include_router(ai_router)
router.include_router(skill_router)
router.include_router(tasks_router)
