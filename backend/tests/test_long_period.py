"""期間が長いと AI（Gemini）の回答が長すぎて途中で切れる。そのときの扱い。

通信は httpx.MockTransport で置き換える（本物の Gemini には接続しない）。
"""

import json

import httpx
import pytest

from app.ai.base import AITooLong
from app.ai.demo import DemoAI
from app.ai.gemini import GeminiAI
from app.api.deps import ai_provider
from app.main import app
from app.models import Plan
from app.schemas import AISchedule, ScheduleContext, TopicNormalization
from app.services.schedule import TOO_LONG_FEEDBACK, TOO_LONG_MESSAGE
from tests.conftest import MEMBER
from tests.test_api import PLAN


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_gemini_sets_max_output_tokens_and_detects_cut_off():
    sent = []

    def handler(request: httpx.Request):
        sent.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {"content": {"parts": [{"text": '{"name": "Py'}]}, "finishReason": "MAX_TOKENS"}
                ]
            },
        )

    ai = GeminiAI("k", "m", client=_client(handler), max_output_tokens=12345)
    with pytest.raises(AITooLong):
        ai.normalize_topic("Python")
    assert sent[0]["generationConfig"]["maxOutputTokens"] == 12345


class CutOffAI(DemoAI):
    """スケジュールの回答が、最初の cut 回だけ長すぎて切れる AI。"""

    def __init__(self, cut: int):
        super().__init__()
        self.cut = cut
        self.feedbacks: list[list[str]] = []

    def normalize_topic(self, text: str, kind: str = "skill") -> TopicNormalization:
        return super().normalize_topic(text, kind)

    def generate_schedule(self, ctx: ScheduleContext) -> AISchedule:
        self.feedbacks.append(list(ctx.feedback))
        if len(self.feedbacks) <= self.cut:
            raise AITooLong("Gemini の回答が長すぎて途中で切れました")
        return super().generate_schedule(ctx)


def _post_with(ai, client):
    app.dependency_overrides[ai_provider] = lambda: ai
    try:
        return client.post("/api/plans", json=PLAN, headers=MEMBER)
    finally:
        app.dependency_overrides.pop(ai_provider, None)


def test_cut_off_once_then_shorter_answer_makes_plan(client):
    ai = CutOffAI(cut=1)
    r = _post_with(ai, client)
    assert r.status_code == 201, r.text
    assert r.json()["ai_note"]["check_passed"] is True
    assert ai.feedbacks[0] == []
    assert ai.feedbacks[1] == [TOO_LONG_FEEDBACK]  # 2回目は「短く」と頼んでいる


def test_cut_off_every_time_returns_clear_message_and_saves_nothing(client, db_session):
    ai = CutOffAI(cut=99)
    r = _post_with(ai, client)
    assert r.status_code == 422, r.text
    assert r.json()["detail"]["message"] == TOO_LONG_MESSAGE
    assert "期間を短く" in TOO_LONG_MESSAGE
    with db_session() as db:
        assert db.query(Plan).count() == 0
