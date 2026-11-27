import datetime as dt
import math

from app.services.calendar import available_dates
from tests.conftest import MEMBER, MEMBER2, MENTOR


def goal(topic: str, purpose: str = "work", can_do=None, goals=None) -> dict:
    return {
        "topic": topic,
        "purpose": purpose,
        "can_do": can_do or [],
        "goals": goals or [f"{topic} を業務で使える"],
    }


def time_slots(start: str, end: str, hours_per_day: float = 3, excluded=(5, 6), unavailable=()) -> list[dict]:
    """S03 の時間帯入力と同じ形（30分ごと）。学習する日の夜に hours_per_day 分を「利用可」にする。

    excluded の曜日と祝日・年末年始は「予定あり」（利用可の枠なし）。unavailable の日付も除く。
    """
    s, e = dt.date.fromisoformat(start), dt.date.fromisoformat(end)
    first = min(19, 24 - math.ceil(hours_per_day))
    slots = []
    for d in available_dates(s, e, list(excluded)):
        if d.isoformat() in unavailable:
            continue
        for i in range(int(hours_per_day * 2)):
            hour, minute = first + i // 2, (i % 2) * 30
            slots.append({"date": d.isoformat(), "hour": hour, "minute": minute, "status": "available"})
    return slots


def plan_body(*topics: str, hours_per_day: float = 3, excluded=(5, 6), **kw) -> dict:
    body = {
        "topics": [goal(t) for t in (topics or ("パイソン",))],
        "start_date": "2026-12-01",
        "end_date": "2026-12-19",
    }
    body.update(kw)
    if "time_slots" not in body:
        body["time_slots"] = time_slots(body["start_date"], body["end_date"], hours_per_day, excluded)
    return body


PLAN = plan_body()


def test_requires_login(client):
    assert client.get("/api/plans").status_code == 401


def test_full_flow(client):
    r = client.post("/api/plans", json=PLAN, headers=MEMBER)
    assert r.status_code == 201, r.text
    plan = r.json()
    assert plan["topic"] == "Python"  # 別名「パイソン」から正規化
    assert plan["status"] == "proposed"
    assert plan["ai_note"]["check_passed"] is True
    assert plan["tasks"] and plan["materials"]
    assert all(m["status"] == "approved" for m in plan["materials"])  # カタログ教材

    r = client.post(f"/api/plans/{plan['id']}/confirm", headers=MEMBER)
    assert r.json()["status"] == "active"

    first = plan["tasks"][0]
    r = client.patch(f"/api/tasks/{first['id']}", json={"status": "done", "memo": "OK"}, headers=MEMBER)
    assert r.json()["task"]["status"] == "done"
    assert r.json()["task"]["actual_hours"] == first["planned_hours"]  # チェック＝予定どおり

    preview = client.post(
        f"/api/plans/{plan['id']}/reschedule/preview", json={"today": "2026-12-03"}, headers=MEMBER
    ).json()
    assert preview["check_passed"] is True
    assert all(d["date"] >= "2026-12-03" for d in preview["days"])
    r = client.post(f"/api/plans/{plan['id']}/reschedule/apply", json=preview, headers=MEMBER)
    assert r.status_code == 200
    tasks = r.json()["tasks"]
    assert any(t["status"] == "done" for t in tasks)  # 完了済みは残る


def test_unknown_topic_uses_search_and_review(client):
    r = client.post(
        "/api/plans",
        json=plan_body("Kubernetes"),
        headers=MEMBER,
    )
    assert r.status_code == 201, r.text
    plan = r.json()
    assert {m["status"] for m in plan["materials"]} == {"ai_pending"}
    assert any(m["type"] == "video" and "動画の長さ" in m["reference_basis"] for m in plan["materials"])

    assert client.get("/api/review/materials", headers=MEMBER).status_code == 403
    pending = client.get("/api/review/materials", headers=MENTOR).json()
    assert len(pending) == len(plan["materials"])
    for m in pending:
        client.post(f"/api/review/materials/{m['id']}/approve", json={"comment": "OK"}, headers=MENTOR)
    assert client.get("/api/review/materials", headers=MENTOR).json() == []
    usage = client.get("/api/usage", headers=MENTOR).json()
    assert any(u["provider"] == "demo" for u in usage)


def test_too_broad_and_non_it_topics(client):
    r = client.post("/api/plans", json=plan_body("AWS"), headers=MEMBER)
    assert r.status_code == 422
    assert "AWS（EC2・VPC）" in r.json()["detail"]["suggestions"]
    r = client.post("/api/plans", json=plan_body("英語"), headers=MEMBER)
    assert r.status_code == 422


def test_input_validation(client):
    no_goal = plan_body()
    no_goal["topics"][0]["goals"] = []
    r = client.post("/api/plans", json=no_goal, headers=MEMBER)
    assert r.status_code == 422
    r = client.post("/api/plans", json=plan_body("Python", "python"), headers=MEMBER)
    assert r.status_code == 422  # 同じ単元が2回
    r = client.post("/api/plans", json=plan_body(*[f"t{i}" for i in range(6)]), headers=MEMBER)
    assert r.status_code == 422  # 単元は5つまで
    r = client.post("/api/plans", json=plan_body(end_date="2026-11-01"), headers=MEMBER)
    assert r.status_code == 422


def test_other_member_cannot_see_plan(client):
    plan = client.post("/api/plans", json=PLAN, headers=MEMBER).json()
    assert client.get(f"/api/plans/{plan['id']}", headers=MEMBER2).status_code == 403
    assert client.get(f"/api/plans/{plan['id']}", headers=MENTOR).status_code == 200


def test_suggest_and_availability(client):
    assert client.get("/api/topics/suggest?q=ec2").status_code == 401  # ログインが必要
    assert client.get("/api/topics/suggest?q=ec2", headers=MEMBER).json()[0]["name"] == "AWS（EC2・VPC）"
    body = plan_body(start_date="2026-12-21", end_date="2027-01-08", hours_per_day=2)
    plan = client.post("/api/plans", json=body, headers=MEMBER).json()
    a = plan["availability"]
    assert a["available_days"] == 11 and a["max_hours"] == 22  # 12/29〜1/3 と土日を除く
    assert a["excluded_days"] == 19 - 11


def test_time_slots_limit_each_day_and_reschedule(client):
    """S03 の時間帯入力：日ごとに空いている時間が違う。作成もリスケも、その日の時間を超えない。"""
    slots = time_slots("2026-12-01", "2026-12-19", 1)  # 平日は夜1時間
    for h in range(9, 13):  # 12/5（土）だけ 9:00〜13:00 の4時間
        for m in (0, 30):
            slots.append({"date": "2026-12-05", "hour": h, "minute": m, "status": "available"})
    slots.append(
        {"date": "2026-12-07", "hour": 8, "minute": 0, "status": "unavailable"}
    )  # 予定ありは数えない
    body = plan_body(time_slots=slots)
    r = client.post("/api/plans", json=body, headers=MEMBER)
    assert r.status_code == 201, r.text
    plan = r.json()
    daily = plan["daily_hours"]
    assert daily["2026-12-05"] == 4 and daily["2026-12-01"] == 1 and "2026-12-06" not in daily
    assert plan["hours_per_day"] == 4  # いちばん多い日
    assert plan["availability"]["max_hours"] == sum(daily.values())
    assert plan["ai_note"]["check_passed"] is True, plan["ai_note"]["check_issues"]

    def per_day(tasks):
        out = {}
        for t in tasks:
            out[t["date"]] = out.get(t["date"], 0) + (
                t["planned_hours"] if "planned_hours" in t else t["hours"]
            )
        return out

    for d, h in per_day(plan["tasks"]).items():
        assert d in daily and h <= daily[d] + 1e-6, (d, h)

    client.post(f"/api/plans/{plan['id']}/confirm", headers=MEMBER)
    preview = client.post(
        f"/api/plans/{plan['id']}/reschedule/preview", json={"today": "2026-12-03"}, headers=MEMBER
    ).json()
    assert preview["check_passed"] is True, preview["check_issues"]
    for day in preview["days"]:
        total = sum(t["hours"] for t in day["tasks"])
        assert day["date"] in daily and total <= daily[day["date"]] + 1e-6, (day["date"], total)


def test_time_slots_without_available_is_rejected(client):
    slots = [{"date": "2026-12-01", "hour": 9, "minute": 0, "status": "unavailable"}]
    r = client.post("/api/plans", json=plan_body(time_slots=slots), headers=MEMBER)
    assert r.status_code == 422 and "学習できる時間帯" in r.json()["detail"]["message"]
    outside = [{"date": "2027-03-01", "hour": 9, "minute": 0, "status": "available"}]
    assert client.post("/api/plans", json=plan_body(time_slots=outside), headers=MEMBER).status_code == 422


def test_calendar_marks_weekends_and_holidays(client):
    assert client.get("/api/calendar?start_date=2026-12-28&end_date=2027-01-12").status_code == 401
    days = client.get("/api/calendar?start_date=2026-12-28&end_date=2027-01-12", headers=MEMBER).json()
    by = {d["date"]: d for d in days}
    assert len(days) == 16
    assert by["2026-12-28"]["workday"] is True  # 月曜
    assert by["2026-12-29"]["workday"] is False and by["2026-12-29"]["holiday"] == "年末年始"
    assert by["2027-01-09"]["workday"] is False and by["2027-01-09"]["holiday"] is None  # 土曜
    assert by["2027-01-11"]["workday"] is False and by["2027-01-11"]["holiday"] == "成人の日"
    assert (
        client.get("/api/calendar?start_date=2027-01-12&end_date=2027-01-01", headers=MEMBER).status_code
        == 422
    )
