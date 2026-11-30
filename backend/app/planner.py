"""条件 → 教材選定 → スケジュール生成 / 診断採点。"""
from collections import defaultdict
from datetime import date

from . import ai, availability, catalog, search
from .schemas import Conditions

WD = "月火水木金土日"
STEP = 0.5  # 学習ブロックの最小単位(h)


def _round(x: float) -> float:
    return round(x / STEP) * STEP


def select_materials(c: Conditions, study_hours: float) -> list[dict]:
    # ① カタログ教材(育成担当レビュー済み)
    pool = [m for m in catalog.MATERIALS.get(c.topic_id, [])
            if m["from"] < c.target_level and m["to"] > c.current_level]

    # ② AI 提案(roadmap.sh / 検索結果)。実在確認できた URL のみ採用
    ai_items: list[dict] = []
    slug = catalog.ROADMAP_SLUG.get(c.topic_id)
    if slug:
        short = c.topic_name.split("/")[0].split("(")[0].strip()
        ai_items.append({"title": f"roadmap.sh — {short}", "url": f"https://roadmap.sh/{slug}",
                         "hours": 0.5, "kind": "ai_suggested",
                         "note": "全体像の把握用。初日に30分で確認します"})
    if not pool:
        weak = " ".join(c.weak_areas)
        hits = search.tavily(f"{c.topic_name} {weak} 入門 公式ドキュメント チュートリアル".replace("  ", " "))
        for m in ai.suggest_materials(c.topic_name, c.target_level, hits, c.weak_areas):
            ai_items.append({"title": m["title"], "url": m["url"], "hours": float(m.get("hours", 3)),
                             "kind": "ai_suggested", "note": m.get("note", "")})
    ai_items = [m for m in ai_items if search.url_exists(m["url"])]

    # ③ AI 生成の実践課題
    a = ai.generate_assignment(c.topic_name, c.target_level, c.goal, c.weak_areas)
    title = a["title"] if a["title"].startswith("実践課題") else f"実践課題:{a['title']}"
    assignment = {"title": title, "url": None, "kind": "ai_generated", "note": a["summary"],
                  "hours": max(_round(study_hours * 0.2), STEP)}

    fixed = sum(m["hours"] for m in ai_items) + assignment["hours"]
    remain = max(study_hours - fixed, 0)
    nominal = sum(m["hours"] for m in pool) or 1
    scaled = [dict(m, kind="catalog", hours=_round(remain * m["hours"] / nominal)) for m in pool]
    items = ai_items + scaled + [assignment]  # 全体像 → 教材 → 実践課題 の順

    # 端数を調整し、合計 = study_hours に揃える
    diff = round(study_hours - sum(m["hours"] for m in items), 2)
    if abs(diff) >= 0.05:
        big = max((m for m in items if m["kind"] != "ai_suggested"), key=lambda m: m["hours"])
        big["hours"] = max(round(big["hours"] + diff, 2), STEP)
    return items


def _short(title: str) -> str:
    return title.split(":")[-1].split("—")[0].strip()[:16]


def build_schedule(days, hpd, materials, review_h, buffer_h) -> list[dict]:
    queue: list[tuple[str, str, float]] = []
    # 復習は短い全体像確認(ai_suggested)を除く教材に、学習時間比で配分
    reviewable = sum(m["hours"] for m in materials if m["kind"] != "ai_suggested") or 1
    for m in materials:
        queue.append(("study", _short(m["title"]), m["hours"]))
        if m["kind"] != "ai_suggested":
            queue.append(("review", "復習:" + _short(m["title"])[:10], review_h * m["hours"] / reviewable))
    queue.append(("buffer", "予備", buffer_h))

    sched, qi = [], 0
    left = queue[0][2]
    for d in days:
        cap, blocks = float(hpd), []
        while cap > 1e-6 and qi < len(queue):
            kind, title, _ = queue[qi]
            use = min(cap, left)
            if blocks and blocks[-1]["title"] == title:
                blocks[-1]["hours"] = round(blocks[-1]["hours"] + use, 2)
            else:
                blocks.append({"kind": kind, "title": title, "hours": round(use, 2)})
            cap -= use
            left -= use
            if left <= 1e-6:
                qi += 1
                left = queue[qi][2] if qi < len(queue) else 0
        sched.append({"date": d.isoformat(), "weekday": WD[d.weekday()], "blocks": blocks})
    return sched


def weekly_breakdown(schedule, start: date) -> list[dict]:
    weeks: dict[int, dict] = {}
    for day in schedule:
        w = (date.fromisoformat(day["date"]) - start).days // 7
        slot = weeks.setdefault(w, {"hours": 0.0, "titles": defaultdict(float)})
        for b in day["blocks"]:
            slot["hours"] += b["hours"]
            slot["titles"][b["title"]] += b["hours"]
    return [{"week": w + 1, "title": max(s["titles"], key=s["titles"].get), "hours": round(s["hours"], 1)}
            for w, s in sorted(weeks.items())]


def build_plan(c: Conditions) -> dict:
    av = availability.calc(c.start_date, c.end_date, c.hours_per_day, c.excluded_weekdays,
                           c.current_level, c.target_level)
    days, _ = availability.working_days(c.start_date, c.end_date, c.excluded_weekdays)
    if not days:
        raise ValueError("学習可能な日がありません。期間や除外曜日を見直してください。")
    materials = select_materials(c, av["study_hours"])
    schedule = build_schedule(days, c.hours_per_day, materials, av["review_hours"], av["buffer_hours"])
    return {
        "title": f"{c.topic_name} Lv{c.current_level} → Lv{c.target_level}",
        "availability": av,
        "materials": materials,
        "schedule": schedule,
        "weekly": weekly_breakdown(schedule, c.start_date),
        "ai_provider": ai.provider(),
    }


def diagnose(questions: list[dict], answers: dict[str, int], declared: int) -> dict:
    """各レベルの正答率が 2/3 以上である最高レベルを推定レベルとする(下位で崩れたらそこで打ち切り)。"""
    by_level: dict[int, list[bool]] = defaultdict(list)
    for q in questions:
        by_level[q["level"]].append(answers.get(q["id"]) == q["answer"])
    estimated = 1
    for lv in sorted(by_level):
        if sum(by_level[lv]) / len(by_level[lv]) >= 0.67:
            estimated = lv
        else:
            break
    correct = sum(a for v in by_level.values() for a in v)
    if estimated < declared:
        msg = f"回答結果から Lv{estimated} 程度と推定されます。Lv{estimated} から始めると無理がありません。"
    elif estimated > declared:
        msg = f"回答結果から Lv{estimated} 程度と推定されます。申告より高いため、開始レベルを上げることもできます。"
    else:
        msg = "自己申告のレベルと一致しています。"
    return {"estimated_level": estimated, "declared_level": declared, "correct": correct,
            "total": len(questions), "message": msg}
