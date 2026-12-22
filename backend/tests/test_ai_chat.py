"""AI 消息状态机与 request_id 幂等。"""

from uuid import uuid4

from app.models.ai_config import AIConfig
from app.models.ai_message import AIMessage
from app.services.ai_gateway import AIGateway
from app.services.chat_service import ChatService
from tests.conftest import auth_headers


def _activate_ai(test_context) -> None:
    with test_context.SessionFactory() as db:
        db.add(
            AIConfig(
                config_key="default",
                api_key_ciphertext="unused-in-mock",
                base_url="https://example.invalid/v1",
                model_name="mock-model",
                status="active",
                config_version=1,
            )
        )
        db.commit()


def test_message_state_machine_and_duplicate_result(test_context, monkeypatch):
    _activate_ai(test_context)
    with test_context.SessionFactory() as db:
        from app.models.user import User
        from app.core.security import create_access_token

        user = db.get(User, test_context.student_id)
        user.password_changed = True
        user.password_complexity_ok = True
        db.commit()
        token, _ = create_access_token(
            subject_id=user.id,
            role="student",
            password_hash=user.password_hash,
            password_changed=True,
            student_id=user.student_id,
        )
    states = {}
    calls = {"count": 0}

    def fake_chat(**_kwargs):
        calls["count"] += 1
        with test_context.SessionFactory() as inspect_db:
            rows = inspect_db.query(AIMessage).order_by(AIMessage.id).all()
            states["during_call"] = [(row.role, row.status) for row in rows]
        return {"content": "回答内容", "usage": 8, "duration_ms": 4}

    monkeypatch.setattr(AIGateway, "chat", staticmethod(fake_chat))
    request_id = str(uuid4())
    payload = {"message": "什么是信息茧房？", "request_id": request_id}
    first = test_context.client.post(
        "/api/v1/ai/chat", json=payload, headers=auth_headers(token)
    )
    second = test_context.client.post(
        "/api/v1/ai/chat", json=payload, headers=auth_headers(token)
    )
    assert first.json()["code"] == 200
    assert second.json()["code"] == 200
    assert first.json()["data"]["message_id"] == second.json()["data"]["message_id"]
    assert calls["count"] == 1
    assert states["during_call"] == [("user", "success"), ("assistant", "pending")]
    with test_context.SessionFactory() as db:
        rows = db.query(AIMessage).order_by(AIMessage.id).all()
        assert len(rows) == 2
        assert rows[1].status == "success"


def test_direct_chat_service_duplicate_does_not_call_twice(test_context, monkeypatch):
    _activate_ai(test_context)
    calls = {"count": 0}

    def fake_chat(**_kwargs):
        calls["count"] += 1
        return {"content": "只调用一次", "usage": 1}

    monkeypatch.setattr(AIGateway, "chat", staticmethod(fake_chat))
    request_id = str(uuid4())
    with test_context.SessionFactory() as db:
        first = ChatService.send_message(
            db,
            user_id=test_context.student_id,
            conversation_id=None,
            content="测试幂等",
            request_id=request_id,
        )
        second = ChatService.send_message(
            db,
            user_id=test_context.student_id,
            conversation_id=first["conversation_id"],
            content="测试幂等",
            request_id=request_id,
        )
    assert calls["count"] == 1
    assert first["message_id"] == second["message_id"]
