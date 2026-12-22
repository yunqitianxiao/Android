"""导入全部 32 张表的 ORM 模型，确保 Base.metadata 可用于测试建表与完整性检查。"""

from app.models.admin_user import AdminUser
from app.models.ai_config import AIConfig
from app.models.ai_conversation import AIConversation
from app.models.ai_message import AIMessage
from app.models.assessment import Assessment
from app.models.assessment_grade import AssessmentGrade
from app.models.assessment_question import AssessmentQuestion
from app.models.assessment_submission import AssessmentSubmission
from app.models.async_task import AsyncTask
from app.models.course import Course
from app.models.course_chapter import CourseChapter
from app.models.course_material import CourseMaterial
from app.models.creation_ai_assist_log import CreationAIAssistLog
from app.models.creation_task import CreationTask
from app.models.creation_work import CreationWork
from app.models.creation_work_version import CreationWorkVersion
from app.models.draft_snapshot import DraftSnapshot
from app.models.file_meta import FileMeta
from app.models.operation_log import OperationLog
from app.models.password_reset_request import PasswordResetRequest
from app.models.peer_review_appeal import PeerReviewAppeal
from app.models.peer_review_assignment import PeerReviewAssignment
from app.models.peer_review_score import PeerReviewScore
from app.models.peer_review_task import PeerReviewTask
from app.models.portrait_evidence import PortraitEvidence
from app.models.portrait_history import PortraitHistory
from app.models.question import Question
from app.models.question_option import QuestionOption
from app.models.role import Role
from app.models.skill_config import SkillConfig
from app.models.user import User
from app.models.user_portrait import UserPortrait

__all__ = [
    "AdminUser",
    "AIConfig",
    "AIConversation",
    "AIMessage",
    "Assessment",
    "AssessmentGrade",
    "AssessmentQuestion",
    "AssessmentSubmission",
    "AsyncTask",
    "Course",
    "CourseChapter",
    "CourseMaterial",
    "CreationAIAssistLog",
    "CreationTask",
    "CreationWork",
    "CreationWorkVersion",
    "DraftSnapshot",
    "FileMeta",
    "OperationLog",
    "PasswordResetRequest",
    "PeerReviewAppeal",
    "PeerReviewAssignment",
    "PeerReviewScore",
    "PeerReviewTask",
    "PortraitEvidence",
    "PortraitHistory",
    "Question",
    "QuestionOption",
    "Role",
    "SkillConfig",
    "User",
    "UserPortrait",
]
