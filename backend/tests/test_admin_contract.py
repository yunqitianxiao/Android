"""D11/D12 回归：学生写接口缺参返回 40001，管理端前后端契约补齐。"""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select

from app.core.security import hash_password
from app.models.admin_user import AdminUser
from app.models.ai_conversation import AIConversation
from app.models.ai_message import AIMessage
from app.models.assessment import Assessment
from app.models.assessment_grade import AssessmentGrade
from app.models.assessment_submission import AssessmentSubmission
from app.models.course import Course
from app.models.creation_ai_assist_log import CreationAIAssistLog
from app.models.creation_task import CreationTask
from app.models.creation_work import CreationWork
from app.models.creation_work_version import CreationWorkVersion
from app.models.peer_review_appeal import PeerReviewAppeal
from app.models.peer_review_assignment import PeerReviewAssignment
from app.models.peer_review_score import PeerReviewScore
from app.models.peer_review_task import PeerReviewTask
from app.models.role import Role
from app.models.user import User
from app.models.user_portrait import UserPortrait
from app.services.skill_service import DIMENSION_KEYS
from tests.conftest import auth_headers


def _teacher(context) -> dict[str, str]:
    return auth_headers(context.teacher_token)


def _student(context) -> dict[str, str]:
    with context.SessionFactory() as db:
        student = db.get(User, context.student_id)
        student.password_changed = True
        db.commit()
    return auth_headers(context.student_token)


def _seed_course(context) -> int:
    with context.SessionFactory() as db:
        course = Course(
            course_code="CONTRACT101",
            course_name="契约验证课程",
            teacher_id=context.teacher_id,
            major="广播电视编导",
            status=1,
        )
        db.add(course)
        db.commit()
        return course.id


def test_student_write_endpoints_reject_missing_fields_with_40001(test_context):
    headers = _student(test_context)
    cases = [
        ("post", "/api/v1/creations/works", {}, "body.task_id"),
        ("post", "/api/v1/creations/ai-assist", {}, "body.work_id"),
        ("post", "/api/v1/reviews/appeals", {}, "body.score_id"),
        ("put", "/api/v1/creations/works/1/draft", {}, "body.client_version"),
        ("post", "/api/v1/reviews/assignments/1/score", {}, "body.scores"),
    ]
    for method, path, payload, field in cases:
        response = getattr(test_context.client, method)(path, json=payload, headers=headers)
        body = response.json()
        assert response.status_code == 200
        assert body["code"] == 40001, (path, body)
        assert field in body["message"], (path, body["message"])


def test_admin_first_login_can_change_password_without_prior_change(test_context):
    """教师端首次登录：登录拿 Token 后只放行改密接口，改完直接可进后台。"""
    client = test_context.client
    with test_context.SessionFactory() as db:
        role = db.scalar(select(Role).where(Role.role_code == "teacher"))
        admin = AdminUser(
            username="firstlogin",
            password_hash=hash_password("123456"),
            real_name="首次登录教师",
            role_id=role.id,
            status=1,
            password_changed=False,
        )
        db.add(admin)
        db.commit()
        admin_id = admin.id

    try:
        login = client.post(
            "/api/v1/auth/admin/login",
            json={"username": "firstlogin", "password": "123456"},
        ).json()
        assert login["code"] == 200, login
        assert login["data"]["password_changed"] is False
        headers = auth_headers(login["data"]["token"])

        assert client.get("/api/v1/auth/me", headers=headers).json()["code"] == 200
        blocked = client.get("/api/v1/admin/dashboard", headers=headers).json()
        assert blocked["code"] == 40104, blocked

        changed = client.put(
            "/api/v1/auth/password",
            json={
                "old_password": "123456",
                "new_password": "Newpass123",
                "confirm_password": "Newpass123",
                "client_token": str(uuid4()),
                "mode": "first",
            },
            headers=headers,
        ).json()
        assert changed["code"] == 200, changed
        assert changed["data"]["password_changed"] is True
        new_headers = auth_headers(changed["data"]["token"])

        assert client.get("/api/v1/admin/dashboard", headers=new_headers).json()["code"] == 200
        assert client.get("/api/v1/admin/dashboard", headers=headers).json()["code"] != 200
    finally:
        with test_context.SessionFactory() as db:
            db.delete(db.get(AdminUser, admin_id))
            db.commit()


def test_admin_course_chapter_question_crud_matches_frontend_contract(test_context):
    headers = _teacher(test_context)

    created = test_context.client.post(
        "/api/v1/admin/courses",
        json={"course_code": "CONTRACT201", "course_name": "新媒体概论", "major": "编导"},
        headers=headers,
    ).json()
    assert created["code"] == 200
    course_id = created["data"]["course_id"]

    updated = test_context.client.put(
        f"/api/v1/admin/courses/{course_id}",
        json={"name": "新媒体概论（改）", "code": "CONTRACT201"},
        headers=headers,
    ).json()
    assert updated["code"] == 200
    listing = test_context.client.get(
        "/api/v1/admin/courses?page=1&page_size=100", headers=headers
    ).json()
    course = next(item for item in listing["data"]["items"] if item["id"] == course_id)
    assert course["course_name"] == "新媒体概论（改）"

    chapter = test_context.client.post(
        f"/api/v1/admin/courses/{course_id}/chapters",
        json={"chapter_no": 1, "title": "第一章"},
        headers=headers,
    ).json()
    assert chapter["code"] == 200
    chapter_id = chapter["data"]["chapter_id"]
    renamed = test_context.client.put(
        f"/api/v1/admin/chapters/{chapter_id}",
        json={"title": "第一章（改）", "sort_order": 3},
        headers=headers,
    ).json()
    assert renamed["code"] == 200
    chapters = test_context.client.get(
        f"/api/v1/admin/courses/{course_id}/chapters", headers=headers
    ).json()["data"]["items"]
    row = next(item for item in chapters if item["id"] == chapter_id)
    assert row["title"] == "第一章（改）"
    assert row["chapter_no"] == 3

    question = test_context.client.post(
        "/api/v1/admin/questions",
        json={
            "course_id": course_id,
            "stem": "题干",
            "question_type": "single",
            "default_score": 5,
            "answer": "A",
            "options": [
                {"key": "A", "text": "选项一"},
                {"key": "B", "text": "选项二"},
            ],
        },
        headers=headers,
    ).json()
    assert question["code"] == 200
    question_id = question["data"]["question_id"]
    edited = test_context.client.put(
        f"/api/v1/admin/questions/{question_id}",
        json={
            "type": "single",
            "stem": "题干（改）",
            "score": 8,
            "answer": "B",
            "options": ["新一", "新二", "新三"],
        },
        headers=headers,
    ).json()
    assert edited["code"] == 200, edited
    questions = test_context.client.get(
        f"/api/v1/admin/questions?page=1&page_size=100&course_id={course_id}",
        headers=headers,
    ).json()["data"]["items"]
    stored = next(item for item in questions if item["id"] == question_id)
    assert stored["stem"] == "题干（改）"
    assert float(stored["default_score"]) == 8
    assert [option["text"] for option in stored["options"]] == ["新一", "新二", "新三"]

    for path in (
        f"/api/v1/admin/questions/{question_id}",
        f"/api/v1/admin/chapters/{chapter_id}",
        f"/api/v1/admin/courses/{course_id}",
    ):
        assert test_context.client.delete(path, headers=headers).json()["code"] == 200


def test_admin_assessment_grades_export_and_delete(test_context):
    headers = _teacher(test_context)
    course_id = _seed_course(test_context)
    with test_context.SessionFactory() as db:
        assessment = Assessment(
            course_id=course_id,
            title="阶段测评",
            max_submit_count=1,
            status=1,
        )
        db.add(assessment)
        db.flush()
        submission = AssessmentSubmission(
            assessment_id=assessment.id,
            user_id=test_context.student_id,
            submit_count=1,
            status="submitted",
        )
        db.add(submission)
        db.flush()
        db.add(
            AssessmentGrade(
                assessment_id=assessment.id,
                submission_id=submission.id,
                user_id=test_context.student_id,
                score=Decimal("88.50"),
                max_score=Decimal("100"),
            )
        )
        db.commit()
        assessment_id = assessment.id

    grades = test_context.client.get(
        f"/api/v1/admin/assessments/{assessment_id}/grades", headers=headers
    ).json()
    assert grades["code"] == 200
    assert grades["data"][0]["student_id"] == "20260001"
    assert grades["data"][0]["score"] == 88.5

    deleted = test_context.client.delete(
        f"/api/v1/admin/assessments/{assessment_id}", headers=headers
    ).json()
    assert deleted["code"] == 200
    listing = test_context.client.get(
        "/api/v1/admin/assessments?page=1&page_size=100", headers=headers
    ).json()["data"]["items"]
    assert all(item["id"] != assessment_id for item in listing)


def test_admin_review_scores_appeals_and_creation_assist_logs(test_context):
    headers = _teacher(test_context)
    course_id = _seed_course(test_context)
    with test_context.SessionFactory() as db:
        task = CreationTask(
            course_id=course_id,
            title="创作任务",
            requirement="完成作品",
            status="published",
        )
        db.add(task)
        db.flush()
        work = CreationWork(
            task_id=task.id,
            user_id=test_context.student_id,
            title="学生作品",
            status="submitted",
        )
        db.add(work)
        db.flush()
        version = CreationWorkVersion(
            work_id=work.id,
            version_no=1,
            title=work.title,
            content="正文",
        )
        db.add(version)
        db.flush()
        work.current_version_id = version.id
        db.add(
            CreationAIAssistLog(
                work_id=work.id,
                user_id=test_context.student_id,
                assist_type="structure",
                request_id="probe-request-id",
            )
        )
        review = PeerReviewTask(
            creation_task_id=task.id,
            title="互评任务",
            dimensions=[{"key": "theme", "weight": 1}],
            status="published",
            published=True,
        )
        db.add(review)
        db.flush()
        assignment = PeerReviewAssignment(
            review_task_id=review.id,
            reviewer_id=test_context.student_id,
            work_id=work.id,
            work_version_id=version.id,
        )
        db.add(assignment)
        db.flush()
        score = PeerReviewScore(
            assignment_id=assignment.id,
            review_task_id=review.id,
            work_id=work.id,
            reviewer_id=None,
            scores={"theme": 5},
            comment="结构完整，论证充分。",
            weighted_avg=Decimal("5.00"),
        )
        db.add(score)
        db.flush()
        appeal = PeerReviewAppeal(
            score_id=score.id,
            review_task_id=review.id,
            work_id=work.id,
            appellant_id=test_context.student_id,
            appeal_reason="评分偏低",
            status="pending",
        )
        db.add(appeal)
        db.commit()
        review_id, work_id, appeal_id = review.id, work.id, appeal.id

    listing = test_context.client.get(
        "/api/v1/admin/reviews?page=1&page_size=100", headers=headers
    ).json()["data"]["items"]
    task_row = next(item for item in listing if item["id"] == review_id)
    assert task_row["dimensions"] == [{"key": "theme", "weight": 1}]
    assert task_row["score_range"] == [1, 5]
    assert "deadline" in task_row

    stats = test_context.client.get(
        f"/api/v1/admin/reviews/{review_id}/statistics", headers=headers
    ).json()
    assert stats["code"] == 200
    assert stats["data"]["assignment_total"] == 1
    assert stats["data"]["completed"] == 0
    assert stats["data"]["pending"] == 1
    assert stats["data"]["dimension_avg"]["theme"] == 5.0
    assert stats["data"]["weighted_avg"] == 5.0

    scores = test_context.client.get(
        f"/api/v1/admin/reviews/{review_id}/scores?page=1&page_size=100",
        headers=headers,
    ).json()
    assert scores["code"] == 200
    assert scores["data"]["items"][0]["work_title"] == "学生作品"

    appeals = test_context.client.get(
        f"/api/v1/admin/reviews/{review_id}/appeals", headers=headers
    ).json()
    assert appeals["code"] == 200
    assert appeals["data"][0]["student_name"] == "测试学生"
    assert appeals["data"][0]["status"] == "pending"

    resolved = test_context.client.post(
        f"/api/v1/admin/reviews/appeals/{appeal_id}/resolve",
        json={"result": "uphold", "comment": "评语确有不妥"},
        headers=headers,
    ).json()
    assert resolved["code"] == 200
    appeals_after = test_context.client.get(
        f"/api/v1/admin/reviews/{review_id}/appeals", headers=headers
    ).json()["data"]
    assert appeals_after[0]["status"] == "resolved"

    logs = test_context.client.get(
        f"/api/v1/admin/creations/works/{work_id}/assist-logs", headers=headers
    ).json()
    assert logs["code"] == 200
    assert logs["data"]["items"][0]["assist_type"] == "structure"


def test_admin_portrait_analytics_conversation_and_skill_contracts(test_context):
    headers = _teacher(test_context)
    course_id = _seed_course(test_context)
    with test_context.SessionFactory() as db:
        student = db.get(User, test_context.student_id)
        class_name = student.class_name
        db.add(
            UserPortrait(
                user_id=test_context.student_id,
                version=1,
                rubric_version="rubric-test",
                dimensions={
                    key: {"score": 80, "status": "evaluated", "confidence": 0.9, "evidence": []}
                    for key in DIMENSION_KEYS
                },
                overall_status="provisional",
                evidence_count=5,
            )
        )
        conversation = AIConversation(
            user_id=test_context.student_id,
            title="契约会话",
            message_count=1,
        )
        db.add(conversation)
        db.flush()
        db.add(
            AIMessage(
                conversation_id=conversation.id,
                user_id=test_context.student_id,
                request_id="probe-message-request",
                role="user",
                content="你好",
                status="success",
            )
        )
        db.commit()
        conversation_id = conversation.id

    filtered = test_context.client.get(
        "/api/v1/admin/portraits?page=1&page_size=20&keyword=20260001&status=provisional",
        headers=headers,
    ).json()
    assert filtered["code"] == 200
    assert filtered["data"]["total"] == 1
    assert filtered["data"]["items"][0]["user_id"] == test_context.student_id

    detail = test_context.client.get(
        f"/api/v1/admin/portraits/{test_context.student_id}", headers=headers
    ).json()
    assert detail["code"] == 200
    assert detail["data"]["user_id"] == test_context.student_id
    assert detail["data"]["dimensions"]["media_ethics"]["score"] == 80

    analytics = test_context.client.get(
        "/api/v1/admin/analytics/class", headers=headers
    ).json()
    assert analytics["code"] == 200
    row = next(item for item in analytics["data"]["items"] if item["class_name"] == class_name)
    assert row["portrait_count"] == 1
    assert row["dimension_avg"]["media_ethics"] == 80.0

    conversation_detail = test_context.client.get(
        f"/api/v1/admin/conversations/{conversation_id}", headers=headers
    ).json()
    assert conversation_detail["code"] == 200
    assert conversation_detail["data"]["items"][0]["message_id"] > 0
    assert conversation_detail["data"]["items"][0]["content"] == "你好"

    versions = test_context.client.get("/api/v1/admin/skill/versions", headers=headers).json()
    assert versions["code"] == 200
    assert isinstance(versions["data"], list)

    dashboard = test_context.client.get("/api/v1/admin/dashboard", headers=headers).json()
    assert dashboard["code"] == 200
    assert dashboard["data"]["students"] >= 1
    assert course_id > 0
