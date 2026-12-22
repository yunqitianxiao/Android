"""画像模型输出硬约束、证据不足和删除联动。"""

from datetime import datetime

import pytest

from app.core.errors import BizError
from app.models.ai_config import AIConfig
from app.models.ai_conversation import AIConversation
from app.models.ai_message import AIMessage
from app.models.operation_log import OperationLog
from app.models.portrait_evidence import PortraitEvidence
from app.models.portrait_history import PortraitHistory
from app.models.user_portrait import UserPortrait
from app.services.ai_gateway import AIGateway
from app.services.portrait_service import PortraitService


def _prepare_dialog(test_context, content="我会比较三个来源并说明核查路径"):
    with test_context.SessionFactory() as db:
        conversation = AIConversation(user_id=test_context.student_id, title="测试会话")
        db.add(conversation)
        db.flush()
        message = AIMessage(
            conversation_id=conversation.id,
            user_id=test_context.student_id,
            request_id="71bb6c02-39d1-45d0-bec3-256a8aa22730",
            role="user",
            content=content,
            status="success",
        )
        db.add(message)
        db.add(
            AIConfig(
                config_key="default",
                api_key_ciphertext="mock",
                base_url="https://example.invalid/v1",
                model_name="mock",
                status="active",
                config_version=1,
            )
        )
        db.commit()
        return conversation.id, message.id


def test_model_score_is_rejected(test_context, monkeypatch):
    conversation_id, message_id = _prepare_dialog(test_context)
    malicious = {
        "dimensions": {
            "information_identification": {
                "score": 99,
                "evidence": [
                    {
                        "message_id": message_id,
                        "conversation_id": conversation_id,
                        "evidence_summary": "能够核查来源",
                        "observed_at": "2026-11-10",
                        "anchor_level": "L3",
                    }
                ],
            }
        }
    }
    monkeypatch.setattr(
        AIGateway,
        "extract_evidence",
        staticmethod(lambda **_kwargs: malicious),
    )
    with test_context.SessionFactory() as db:
        with pytest.raises(BizError):
            PortraitService.analyze(
                db, test_context.student_id, [conversation_id]
            )
        assert db.query(UserPortrait).count() == 0
        assert db.query(PortraitEvidence).count() == 0


def test_insufficient_evidence_forces_score_null(test_context, monkeypatch):
    conversation_id, _ = _prepare_dialog(test_context)
    monkeypatch.setattr(
        AIGateway,
        "extract_evidence",
        staticmethod(
            lambda **_kwargs: {
                "dimensions": {
                    "information_acquisition": {"evidence": []}
                }
            }
        ),
    )
    with test_context.SessionFactory() as db:
        PortraitService.analyze(db, test_context.student_id, [conversation_id])
        portrait = db.query(UserPortrait).one()
        assert len(portrait.dimensions) == 5
        assert all(
            item["score"] is None
            and item["status"] == "insufficient_evidence"
            for item in portrait.dimensions.values()
        )


def test_purge_unlinks_and_sanitizes_all_snapshots(test_context):
    conversation_id, message_id = _prepare_dialog(test_context, "被删除的会话证据")
    with test_context.SessionFactory() as db:
        portrait = UserPortrait(
            user_id=test_context.student_id,
            version=1,
            rubric_version="rubric-2026-11-09",
            dimensions={
                "information_acquisition": {
                    "score": 70,
                    "status": "provisional",
                    "confidence": 0.7,
                    "evidence": [
                        {
                            "message_id": message_id,
                            "conversation_id": conversation_id,
                            "evidence_summary": "被删除的会话证据",
                            "anchor_level": "L3",
                        }
                    ],
                }
            },
            overall_status="provisional",
            evidence_count=1,
        )
        db.add(portrait)
        db.flush()
        db.add(
            PortraitEvidence(
                portrait_id=portrait.id,
                user_id=test_context.student_id,
                dimension_key="information_acquisition",
                conversation_id=conversation_id,
                message_id=message_id,
                summary="被删除的会话证据",
                anchor_level="L3",
                observed_at=datetime(2026, 11, 10),
            )
        )
        db.add(
            PortraitHistory(
                user_id=test_context.student_id,
                version=1,
                snapshot={
                    "dimensions": {
                        "information_acquisition": {
                            "score": 70,
                            "evidence": [
                                {
                                    "message_id": message_id,
                                    "conversation_id": conversation_id,
                                    "evidence_summary": "被删除的会话证据",
                                }
                            ],
                            "evidence_summary": "被删除的会话证据",
                        }
                    }
                },
                change_note="旧版本",
            )
        )
        db.commit()
        result = PortraitService.purge_conversation_data(
            db,
            test_context.student_id,
            "conversation",
            [conversation_id],
            "8f62798b-2ab1-4fc5-a864-ccb90676cf0b",
        )
        assert result["messages_deleted"] == 1
        assert db.query(AIMessage).count() == 0
        assert db.query(PortraitEvidence).count() == 0
        old_history = db.query(PortraitHistory).filter_by(version=1).one()
        assert old_history.sanitized is True
        assert "被删除的会话证据" not in str(old_history.snapshot)
        current = db.query(UserPortrait).one()
        assert all(
            value["score"] is None for value in current.dimensions.values()
        )
        assert db.query(OperationLog).filter_by(action="purge_conversation").count() == 1
