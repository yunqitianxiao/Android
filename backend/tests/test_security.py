"""密码门禁与 API Key 日志/响应脱敏。"""

from app.core.security import decrypt_secret
from app.models.ai_config import AIConfig
from app.services.ai_gateway import AIGateway
from tests.conftest import auth_headers


def test_password_change_gate_and_complexity(test_context):
    response = test_context.client.post(
        "/api/v1/ai/chat",
        json={
            "message": "测试",
            "request_id": "4e6e341b-5d18-4bb8-ae20-d1be25f57112",
        },
        headers=auth_headers(test_context.student_token),
    )
    assert response.status_code == 200
    assert response.json()["code"] == 40104

    weak = test_context.client.put(
        "/api/v1/auth/password",
        json={
            "old_password": "123456",
            "new_password": "abcdefgh",
            "confirm_password": "abcdefgh",
            "client_token": "41f019bd-1eb4-4d2e-9827-70db730793f4",
            "mode": "first",
        },
        headers=auth_headers(test_context.student_token),
    )
    assert weak.status_code == 200
    assert weak.json()["code"] == 40006


def test_api_key_never_in_response_logs_or_plaintext_db(
    test_context, monkeypatch, caplog
):
    secret = "sk-live-SECRET-MUST-NOT-LEAK-9876543210"
    monkeypatch.setattr(
        AIGateway, "test_connection", staticmethod(lambda *_args, **_kwargs: True)
    )
    caplog.set_level("DEBUG")
    response = test_context.client.post(
        "/api/v1/admin/ai/apikey",
        json={
            "api_key": secret,
            "base_url": "https://ai.example.edu/v1",
            "model_name": "demo-model",
            "client_token": "2d70fb9e-56c8-4144-8d3c-3a0bd6d94c2d",
        },
        headers=auth_headers(test_context.teacher_token),
    )
    assert response.status_code == 200
    assert response.json()["code"] == 200
    assert secret not in response.text
    assert secret not in caplog.text
    with test_context.SessionFactory() as db:
        row = db.query(AIConfig).filter_by(config_key="default").one()
        assert row.api_key_ciphertext != secret
        assert secret not in row.api_key_ciphertext
        assert decrypt_secret(row.api_key_ciphertext) == secret
