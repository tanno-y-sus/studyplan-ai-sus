"""AI や検索が長い文字を返しても、データベースのエラー（500）にしない。

SQLite は文字数の上限を無視するが、Docker の PostgreSQL は上限を超えるとエラーになる。
CI では TEST_DATABASE_URL で PostgreSQL でも実行する。
"""

from sqlalchemy import select

from app.ai.demo import DemoAI
from app.api.deps import ai_provider
from app.main import app
from app.models import Material, Topic
from app.schemas import AISchedule, ScheduleContext, SearchCandidate, TopicNormalization
from app.search.router import SearchOutcome
from app.services import materials as materials_service
from tests.conftest import MEMBER
from tests.test_api import plan_body

LONG = "とても長い説明" * 100  # 700文字
LONG_URL = "https://qiita.com/someone/items/" + "a" * 600


class LongAI(DemoAI):
    def normalize_topic(self, text: str, kind: str = "skill") -> TopicNormalization:
        out = super().normalize_topic(text, kind)
        return out.model_copy(update={"category": "プログラミング言語（" + LONG + "）"})

    def generate_schedule(self, ctx: ScheduleContext) -> AISchedule:
        out = super().generate_schedule(ctx)
        materials = [m.model_copy(update={"reference_basis": LONG}) for m in out.materials]
        days = [
            d.model_copy(update={"tasks": [t.model_copy(update={"title": t.title + LONG}) for t in d.tasks]})
            for d in out.days
        ]
        return out.model_copy(update={"materials": materials, "days": days})


def _long_search(db, topic, providers=None, cfg=None, exam=False):
    return SearchOutcome(
        candidates=[
            SearchCandidate(
                title="公式 " + LONG,
                url="https://docs.python.org/3/tutorial/",
                source="tavily",
                type="official_doc",
            ),
            SearchCandidate(title="記事 " + LONG, url=LONG_URL, source="qiita", type="article"),
        ],
        used=["tavily", "qiita"],
    )


def test_long_ai_and_search_values_are_saved(client, db_session, monkeypatch):
    monkeypatch.setattr(materials_service, "search_materials", _long_search)
    monkeypatch.setattr(materials_service, "uses_demo_search", lambda cfg=None: False)
    app.dependency_overrides[ai_provider] = LongAI
    try:
        r = client.post("/api/plans", json=plan_body("Rust"), headers=MEMBER)
    finally:
        app.dependency_overrides.pop(ai_provider, None)
    assert r.status_code == 201, r.text
    plan = r.json()
    assert all(len(t["title"]) <= 300 for t in plan["tasks"])
    assert all(len(m["reference_basis"]) <= 300 for m in plan["materials"])
    with db_session() as db:
        topic = db.scalar(select(Topic).where(Topic.name == "Rust"))
        assert len(topic.category) <= 50
        titles = db.scalars(select(Material.title)).all()
        assert titles and all(len(t) <= 300 for t in titles)
        assert LONG_URL not in db.scalars(select(Material.url)).all()  # 長すぎる URL は保存しない


def test_unexpected_error_returns_japanese_message(client, monkeypatch):
    from fastapi.testclient import TestClient

    from app.services import plans as plan_service

    def boom(*args, **kwargs):
        raise RuntimeError("想定外")

    monkeypatch.setattr(plan_service, "create_plan", boom)
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/plans", json=plan_body(), headers=MEMBER)
    assert r.status_code == 500
    assert "docker compose logs backend" in r.json()["detail"]["message"]
