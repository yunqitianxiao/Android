"""学生端四模块：资料、测评、创作、互评的真实查库与写接口。"""

from __future__ import annotations

from app.core.security import create_access_token, hash_password
from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.models.course import Course
from app.models.creation_task import CreationTask
from app.models.creation_work import CreationWork
from app.models.creation_work_version import CreationWorkVersion
from app.models.file_meta import FileMeta
from app.models.peer_review_assignment import PeerReviewAssignment
from app.models.peer_review_score import PeerReviewScore
from app.models.peer_review_task import PeerReviewTask
from app.models.question import Question
from app.models.user import User
from tests.conftest import auth_headers


def _unlock_student(context) -> dict[str, str]:
    with context.SessionFactory() as db:
        student = db.get(User, context.student_id)
        student.password_changed = True
        db.commit()
    return auth_headers(context.student_token)


def _seed_course(context) -> int:
    with context.SessionFactory() as db:
        course = Course(
            course_code="NEWMEDIA101",
            course_name="新媒体概论",
            teacher_id=context.teacher_id,
            major="广播电视编导",
            class_scope=["编导2401", "网新2401"],
            status=1,
        )
        db.add(course)
        db.commit()
        return course.id


def _second_student(context) -> tuple[int, dict[str, str]]:
    with context.SessionFactory() as db:
        student = User(
            student_id="20260002",
            name="李同学",
            password_hash=hash_password("123456"),
            password_changed=True,
            password_complexity_ok=True,
            major="广播电视编导",
            class_name="编导2401",
            status=1,
        )
        db.add(student)
        db.commit()
        token, _ = create_access_token(
            subject_id=student.id,
            role="student",
            password_hash=student.password_hash,
            password_changed=True,
            student_id=student.student_id,
        )
    return student.id, auth_headers(token)


def test_student_materials_are_read_from_file_meta(test_context):
    headers = _unlock_student(test_context)
    with test_context.SessionFactory() as db:
        db.add(
            FileMeta(
                biz_type="material",
                biz_ref_type="course_material",
                biz_ref_id=1,
                original_name="第一讲-媒介环境.pdf",
                stored_path="material/202611/a.pdf",
                mime_type="application/pdf",
                size_bytes=2048,
                uploaded_by=test_context.teacher_id,
            )
        )
        db.commit()
    listing = test_context.client.get("/api/v1/materials", headers=headers)
    body = listing.json()
    assert body["code"] == 200
    assert body["data"]["total"] == 1
    item = body["data"]["items"][0]
    assert item["title"] == "第一讲-媒介环境.pdf"
    assert item["downloadable"] is True

    detail = test_context.client.get(
        f"/api/v1/materials/{item['id']}", headers=headers
    )
    assert detail.json()["data"]["file_name"] == "第一讲-媒介环境.pdf"


def test_student_assessment_flow_hides_answers_and_rejects_duplicate(test_context):
    headers = _unlock_student(test_context)
    course_id = _seed_course(test_context)
    with test_context.SessionFactory() as db:
        assessment = Assessment(
            course_id=course_id,
            title="第一单元测评",
            description="覆盖推荐机制",
            max_submit_count=2,
            status=1,
        )
        db.add(assessment)
        db.flush()
        question = Question(
            course_id=course_id,
            stem="算法推荐可能带来哪些影响？",
            question_type="single",
            default_score=10,
            answer="B",
        )
        db.add(question)
        db.flush()
        db.add(
            AssessmentQuestion(
                assessment_id=assessment.id,
                question_id=question.id,
                question_order=1,
                score=10,
                question_version=1,
                question_snapshot={
                    "question_id": question.id,
                    "stem": question.stem,
                    "question_type": "single",
                    "answer": "B",
                    "analysis": "考察机制认知",
                    "options": [
                        {"key": "A", "text": "只有正面", "is_correct": False},
                        {"key": "B", "text": "效率与风险并存", "is_correct": True},
                    ],
                },
            )
        )
        db.commit()
        assessment_id = assessment.id

    listing = test_context.client.get("/api/v1/assessments", headers=headers).json()
    assert listing["data"]["total"] == 1
    assert listing["data"]["items"][0]["submit_status"] is None

    questions = test_context.client.get(
        f"/api/v1/assessments/{assessment_id}/questions", headers=headers
    ).json()["data"]["items"]
    snapshot = questions[0]["question_snapshot"]
    assert "answer" not in snapshot and "analysis" not in snapshot
    assert all("is_correct" not in option for option in snapshot["options"])

    submitted = test_context.client.post(
        f"/api/v1/assessments/{assessment_id}/submit",
        data={"objective_answers": '{"1": "B"}', "client_token": "c-1"},
        headers=headers,
    ).json()
    assert submitted["code"] == 200
    assert submitted["data"]["submit_count"] == 1

    duplicate = test_context.client.post(
        f"/api/v1/assessments/{assessment_id}/submit",
        data={"objective_answers": '{"1": "B"}', "submit_count": "1"},
        headers=headers,
    ).json()
    assert duplicate["code"] == 40904
    assert duplicate["data"]["submission_id"] == submitted["data"]["submission_id"]

    after = test_context.client.get("/api/v1/assessments", headers=headers).json()
    assert after["data"]["items"][0]["submit_status"] == "submitted"
    records = test_context.client.get(
        "/api/v1/assessments/submissions", headers=headers
    ).json()
    assert records["data"]["total"] == 1


def _seed_creation_task(context, course_id: int, **overrides) -> int:
    with context.SessionFactory() as db:
        task = CreationTask(
            course_id=course_id,
            title=overrides.get("title", "短视频策划"),
            requirement="围绕城市声音完成一份策划案",
            max_submit_count=overrides.get("max_submit_count", 2),
            ai_assist_enabled=overrides.get("ai_assist_enabled", False),
            class_scope=overrides.get("class_scope"),
            status="published",
        )
        db.add(task)
        db.commit()
        return task.id


def test_creation_draft_submit_is_versioned_and_idempotent(test_context):
    headers = _unlock_student(test_context)
    course_id = _seed_course(test_context)
    task_id = _seed_creation_task(test_context, course_id)

    tasks = test_context.client.get("/api/v1/creations/tasks", headers=headers).json()
    assert tasks["data"]["total"] == 1
    assert tasks["data"]["items"][0]["my_work"] is None

    created = test_context.client.post(
        "/api/v1/creations/works",
        json={"task_id": task_id, "client_token": "w-1"},
        headers=headers,
    ).json()
    assert created["code"] == 200
    work_id = created["data"]["work_id"]
    again = test_context.client.post(
        "/api/v1/creations/works",
        json={"task_id": task_id, "client_token": "w-2"},
        headers=headers,
    ).json()
    assert again["data"]["work_id"] == work_id and again["data"]["created"] is False

    saved = test_context.client.put(
        f"/api/v1/creations/works/{work_id}/draft",
        json={"content": "第一版草稿", "file_ids": [], "client_version": 1},
        headers=headers,
    ).json()
    assert saved["code"] == 200 and saved["data"]["text_length"] == 5
    restored = test_context.client.get(
        f"/api/v1/creations/works/{work_id}/draft", headers=headers
    ).json()
    assert restored["data"]["content"] == "第一版草稿"

    payload = {
        "title": "城市声音策划案",
        "content": "第一版正文",
        "ai_declared": False,
        "client_version": 1,
    }
    first = test_context.client.post(
        f"/api/v1/creations/works/{work_id}/submit", json=payload, headers=headers
    ).json()
    assert first["code"] == 200
    assert first["data"]["version_no"] == 1 and first["data"]["submit_count"] == 1
    repeated = test_context.client.post(
        f"/api/v1/creations/works/{work_id}/submit", json=payload, headers=headers
    ).json()
    assert repeated["data"]["version_no"] == 1
    assert repeated["data"]["submit_count"] == 1

    versions = test_context.client.get(
        f"/api/v1/creations/works/{work_id}/versions", headers=headers
    ).json()
    assert versions["data"]["total"] == 1

    mine = test_context.client.get(
        "/api/v1/creations/works/mine", headers=headers
    ).json()
    assert mine["data"]["items"][0]["status"] == "submitted"

    assist = test_context.client.post(
        "/api/v1/creations/ai-assist",
        json={"work_id": work_id, "assist_type": "topic"},
        headers=headers,
    ).json()
    assert assist["code"] == 40301


def test_creation_rejects_out_of_class_task(test_context):
    headers = _unlock_student(test_context)
    course_id = _seed_course(test_context)
    task_id = _seed_creation_task(
        test_context, course_id, title="只给网新班", class_scope=["网新2401"]
    )
    listing = test_context.client.get("/api/v1/creations/tasks", headers=headers).json()
    assert listing["data"]["total"] == 0
    detail = test_context.client.get(
        f"/api/v1/creations/tasks/{task_id}", headers=headers
    ).json()
    assert detail["code"] == 40401


def test_review_score_anonymous_and_appeal(test_context):
    headers = _unlock_student(test_context)
    other_id, other_headers = _second_student(test_context)
    course_id = _seed_course(test_context)
    task_id = _seed_creation_task(test_context, course_id)
    with test_context.SessionFactory() as db:
        work = CreationWork(
            task_id=task_id,
            user_id=other_id,
            title="李同学的作品",
            status="submitted",
            submit_count=1,
        )
        db.add(work)
        db.flush()
        version = CreationWorkVersion(
            work_id=work.id,
            version_no=1,
            title="李同学的作品",
            content="作品正文",
            ai_declared=False,
        )
        db.add(version)
        db.flush()
        work.current_version_id = version.id
        review_task = PeerReviewTask(
            creation_task_id=task_id,
            title="第二次作品互评",
            anonymous=True,
            dimensions=[
                {"key": "theme", "name": "主题与立意", "weight": 0.6},
                {"key": "creativity", "name": "内容创意", "weight": 0.4},
            ],
            comment_min_length=5,
            published=True,
            status="published",
        )
        db.add(review_task)
        db.flush()
        assignment = PeerReviewAssignment(
            review_task_id=review_task.id,
            reviewer_id=test_context.student_id,
            work_id=work.id,
            work_version_id=version.id,
        )
        db.add(assignment)
        db.commit()
        assignment_id = assignment.id

    listing = test_context.client.get(
        "/api/v1/reviews/assignments", headers=headers
    ).json()
    assert listing["data"]["total"] == 1
    assert listing["data"]["items"][0]["work_title"] == "李同学的作品"
    assert "student_id" not in listing["data"]["items"][0]

    short = test_context.client.post(
        f"/api/v1/reviews/assignments/{assignment_id}/score",
        json={
            "scores": {"theme": 4, "creativity": 5},
            "comment": "好",
            "client_token": "7d2a4f1e-2f3b-4b63-9f29-2c9f8a3b6d51",
        },
        headers=headers,
    ).json()
    assert short["code"] == 40004

    scored = test_context.client.post(
        f"/api/v1/reviews/assignments/{assignment_id}/score",
        json={
            "scores": {"theme": 4, "creativity": 5},
            "comment": "选题准确，结构清晰",
            "client_token": "7d2a4f1e-2f3b-4b63-9f29-2c9f8a3b6d52",
        },
        headers=headers,
    ).json()
    assert scored["code"] == 200
    assert scored["data"]["weighted_avg"] == 4.4
    with test_context.SessionFactory() as db:
        score = db.query(PeerReviewScore).one()
        assert score.reviewer_id is None  # 匿名任务不写评阅人
        score_id = score.id

    duplicate = test_context.client.post(
        f"/api/v1/reviews/assignments/{assignment_id}/score",
        json={
            "scores": {"theme": 4, "creativity": 5},
            "comment": "选题准确，结构清晰",
            "client_token": "7d2a4f1e-2f3b-4b63-9f29-2c9f8a3b6d53",
        },
        headers=headers,
    ).json()
    assert duplicate["code"] == 40904

    mine = other_headers and test_context.client.get(
        "/api/v1/reviews/results/mine", headers=other_headers
    ).json()
    assert mine["data"]["total"] == 1
    assert mine["data"]["items"][0]["review_count"] == 1
    assert mine["data"]["items"][0]["weighted_avg"] == 4.4

    appeal = test_context.client.post(
        "/api/v1/reviews/appeals",
        json={"score_id": score_id, "appeal_reason": "评语与作品内容不符"},
        headers=other_headers,
    ).json()
    assert appeal["code"] == 200
    assert appeal["data"]["appeal"]["status"] == "pending"
    repeated = test_context.client.post(
        "/api/v1/reviews/appeals",
        json={"score_id": score_id, "appeal_reason": "再次申诉"},
        headers=other_headers,
    ).json()
    assert repeated["code"] == 40908

    student_appeals = test_context.client.get(
        "/api/v1/reviews/appeals", headers=other_headers
    ).json()
    assert student_appeals["data"]["total"] == 1
