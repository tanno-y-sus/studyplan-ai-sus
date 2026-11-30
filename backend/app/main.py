from datetime import date

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from . import ai, availability, catalog, planner
from .db import Base, engine, get_db, migrate
from .models import Plan
from .schemas import AvailabilityReq, Conditions, DiagnosisResultReq

Base.metadata.create_all(engine)
migrate()
app = FastAPI(title="StudyPlan AI")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"],
                   allow_methods=["*"], allow_headers=["*"])


@app.get("/api/health")
def health():
    return {"ok": True, "ai_provider": ai.provider()}


@app.get("/api/topics")
def topics(q: str = ""):
    ql = q.strip().lower()
    if not ql:
        return []
    hits = [t for t in catalog.TOPICS
            if ql in t["name"].lower() or any(ql in k or k in ql for k in t["keywords"])]
    if not hits:  # カタログに無い → AI 探索で受ける
        hits = [{"id": "ai-" + ql.replace(" ", "-"), "name": q.strip(), "source": "ai"}]
    return [{"id": t["id"], "name": t["name"], "source": t["source"], "broad": t.get("broad", False)}
            for t in hits]


@app.get("/api/levels/{topic_id}")
def levels(topic_id: str):
    return {"levels": catalog.LEVELS, "guide": catalog.LEVEL_GUIDE.get(topic_id, {})}


@app.post("/api/availability")
def availability_calc(r: AvailabilityReq):
    if r.end_date < r.start_date:
        raise HTTPException(400, "終了日は開始日以降にしてください。")
    return availability.calc(r.start_date, r.end_date, r.hours_per_day, r.excluded_weekdays,
                             r.current_level, r.target_level)


@app.get("/api/diagnosis/{topic_id}")
def diagnosis_questions(topic_id: str, topic_name: str = "", current_level: int = 2, target_level: int = 3):
    """診断問題は AI が生成する。AI が使えない場合のみ、カタログのレビュー済み問題で代替する。"""
    qs = ai.generate_questions(topic_name or topic_id, current_level, target_level)
    reviewed = False
    if not qs:
        qs = catalog.QUESTIONS.get(topic_id, [])[:3]
        reviewed = bool(qs)
    if not qs:
        raise HTTPException(404, "診断問題を用意できませんでした。スキップして提案へ進んでください。")
    return {"reviewed": reviewed, "questions": qs}


@app.post("/api/diagnosis/result")
def diagnosis_result(r: DiagnosisResultReq):
    answers = {a.question_id: a.choice for a in r.answers}
    base = planner.diagnose(r.questions, answers, r.declared_level)
    return ai.evaluate_diagnosis(r.topic_name or r.topic_id, r.questions, answers, r.declared_level, base)


@app.post("/api/plan/propose")
def propose(c: Conditions):
    if c.end_date < c.start_date:
        raise HTTPException(400, "終了日は開始日以降にしてください。")
    if c.target_level <= c.current_level:
        raise HTTPException(400, "目標レベルは現在のレベルより高くしてください。")
    try:
        return planner.build_plan(c)
    except ValueError as e:
        raise HTTPException(400, str(e))


def effective_status(p: Plan) -> str:
    """ready(学習開始前) / active(学習中) / completed(完了)。旧データの confirmed/draft は ready 扱い。"""
    if p.status == "active":
        return "completed" if p.end_date < date.today() else "active"
    return "ready"


def task_key(day: str, idx: int) -> str:
    return f"{day}:{idx}"


def plan_progress(p: Plan) -> dict:
    done = set(p.done_tasks or [])
    total = done_h = 0.0
    for day in p.proposal["schedule"]:
        for i, b in enumerate(day["blocks"]):
            total += b["hours"]
            if task_key(day["date"], i) in done:
                done_h += b["hours"]
    pct = round(done_h / total * 100) if total else 0
    return {"done_hours": round(done_h, 2), "total_hours": round(total, 2), "percent": pct}


def get_or_404(db: Session, plan_id: int) -> Plan:
    p = db.get(Plan, plan_id)
    if not p:
        raise HTTPException(404, "プランが見つかりません")
    return p


@app.post("/api/plans")
def save_plan(body: dict, db: Session = Depends(get_db)):
    c = Conditions(**body["conditions"])
    p = Plan(topic_id=c.topic_id, topic_name=c.topic_name, current_level=c.current_level,
             target_level=c.target_level, start_date=c.start_date, end_date=c.end_date,
             hours_per_day=c.hours_per_day, excluded_weekdays=c.excluded_weekdays, goal=c.goal,
             proposal=body["proposal"], status="ready", done_tasks=[])
    db.add(p)
    db.commit()
    return {"id": p.id}


@app.get("/api/plans")
def list_plans(db: Session = Depends(get_db)):
    rows = db.query(Plan).order_by(Plan.created_at.desc()).all()
    return [{"id": p.id, "title": p.proposal["title"], "start_date": p.start_date, "end_date": p.end_date,
             "total_hours": p.proposal["availability"]["total_hours"], "status": effective_status(p)}
            for p in rows]


@app.post("/api/plans/{plan_id}/start")
def start_plan(plan_id: int, db: Session = Depends(get_db)):
    p = get_or_404(db, plan_id)
    if effective_status(p) != "ready":
        raise HTTPException(400, "このプランは既に学習を開始しています。")
    p.status = "active"
    db.commit()
    return {"id": p.id, "status": effective_status(p)}


@app.delete("/api/plans/{plan_id}")
def delete_plan(plan_id: int, db: Session = Depends(get_db)):
    db.delete(get_or_404(db, plan_id))
    db.commit()
    return {"ok": True}


@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db)):
    """学習中のプランの今日のタスクと、学習中・完了プランの進捗を返す。学習開始前のプランは含めない。"""
    today = date.today().isoformat()
    tasks, progress = [], []
    rows = db.query(Plan).order_by(Plan.created_at.desc()).all()
    for p in rows:
        st = effective_status(p)
        if st == "ready":
            continue
        pr = plan_progress(p)
        progress.append({"id": p.id, "title": p.proposal["title"], "status": st,
                         "current_level": p.current_level, "target_level": p.target_level,
                         "start_date": p.start_date, "end_date": p.end_date, **pr})
        if st != "active":
            continue
        done = set(p.done_tasks or [])
        for day in p.proposal["schedule"]:
            if day["date"] != today:
                continue
            for i, b in enumerate(day["blocks"]):
                k = task_key(day["date"], i)
                tasks.append({"plan_id": p.id, "plan_title": p.proposal["title"], "key": k,
                              "kind": b["kind"], "title": b["title"], "hours": b["hours"],
                              "done": k in done})
    return {"today": today, "tasks": tasks, "progress": progress}


@app.post("/api/plans/{plan_id}/tasks")
def toggle_task(plan_id: int, body: dict, db: Session = Depends(get_db)):
    p = get_or_404(db, plan_id)
    key, done = body.get("key"), bool(body.get("done"))
    cur = set(p.done_tasks or [])
    cur.add(key) if done else cur.discard(key)
    p.done_tasks = sorted(cur)  # 新しいリストを代入してJSON変更を検知させる
    db.commit()
    return {"ok": True}


@app.get("/api/plans/{plan_id}")
def get_plan(plan_id: int, db: Session = Depends(get_db)):
    p = get_or_404(db, plan_id)
    return {"id": p.id, "proposal": p.proposal, "status": effective_status(p)}
