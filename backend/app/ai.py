"""Gemini API 専用の AI 層。キー未設定・API 失敗時はモック相当の結果にフォールバックする。"""
import json
import os
import re

import httpx

TIMEOUT = 40


def provider() -> str:
    return "gemini" if os.getenv("GEMINI_API_KEY") else "mock"


def _complete(prompt: str) -> str:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY が未設定です")
    model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    r = httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        params={"key": key}, timeout=TIMEOUT,
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"responseMimeType": "application/json"}})
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def _json(prompt: str):
    text = _complete(prompt)
    m = re.search(r"[\[{].*[\]}]", text, re.S)
    return json.loads(m.group(0) if m else text)


def _weak_text(weak_areas: list[str] | None) -> str:
    return f" スキル診断で判明した苦手分野:{'、'.join(weak_areas)}(重点的に扱うこと)。" if weak_areas else ""


def generate_assignment(topic_name: str, level: int, goal: str, weak_areas: list[str] | None = None) -> dict:
    try:
        d = _json(
            f"IT学習者向けの実践課題を1つ作成。トピック:{topic_name} 目標レベル:Lv{level} "
            f"目的:{goal or '特になし'}。{_weak_text(weak_areas)}"
            '日本語で JSON {"title": "...", "summary": "手順の概要を1文"} のみ出力。')
        return {"title": d["title"], "summary": d["summary"]}
    except Exception:
        return {"title": f"{topic_name} のハンズオン",
                "summary": "学んだ内容を手順書にまとめながら、小さな成果物を作る(構築→動作確認→後片付けまで)"}


def _valid_question(q) -> bool:
    return (isinstance(q, dict) and {"id", "level", "text", "choices", "answer"} <= q.keys()
            and isinstance(q["choices"], list) and len(q["choices"]) >= 2
            and isinstance(q["answer"], int) and 0 <= q["answer"] < len(q["choices"])
            and isinstance(q["level"], int))


def generate_questions(topic_name: str, current_level: int, target_level: int, n: int = 3) -> list[dict]:
    """自己申告レベル付近〜目標レベルまでを測れる 4 択問題を AI が作成する。"""
    lo, hi = max(current_level - 1, 1), min(max(target_level, current_level + 1), 5)
    try:
        d = _json(
            f"IT技術『{topic_name}』のスキル診断用 4択問題を Lv{lo}〜Lv{hi} 相当で{n}問作成。"
            f"レベルが偏らないよう易→難の順に並べる。レベル基準: 1=未経験 2=入門 3=初級 4=中級 5=実務。"
            '日本語。JSON 配列のみ: [{"id":"q1","level":2,"text":"...","choices":["..","..","..","わからない"],"answer":0}] '
            "id は q1,q2,... 最後の選択肢は必ず『わからない』(正解にしない)、answer は正解の index(正解位置は散らす)。")
        qs = [q for q in d if _valid_question(q)][:n]
        return qs if len(qs) == n else []
    except Exception:
        return []


def evaluate_diagnosis(topic_name: str, questions: list[dict], answers: dict[str, int],
                       declared: int, fallback: dict) -> dict:
    """回答を AI が評価し、推定レベル・得意/苦手分野・講評を返す。失敗時は採点ロジックの結果(fallback)を使う。"""
    rows = []
    for q in questions:
        a = answers.get(q["id"])
        rows.append({"level": q["level"], "question": q["text"],
                     "choices": q["choices"], "correct": q["answer"], "user_answer": a,
                     "is_correct": a == q["answer"]})
    try:
        d = _json(
            f"IT技術『{topic_name}』のスキル診断結果を評価してください。自己申告レベルは Lv{declared}。"
            "レベル基準: 1=未経験 2=入門 3=初級 4=中級 5=実務。「わからない」は不正解として扱う。"
            f"回答データ:{json.dumps(rows, ensure_ascii=False)} "
            '日本語で JSON のみ出力: {"estimated_level": 1〜5の整数, "weak_areas": ["苦手分野を短く(最大3件)"], '
            '"strong_areas": ["得意分野を短く(最大3件)"], "message": "講評と学習の進め方を2文以内"}')
        lv = int(d["estimated_level"])
        if not 1 <= lv <= 5:
            raise ValueError("level out of range")
        strs = lambda k: [str(x)[:40] for x in d.get(k, []) if x][:3]  # noqa: E731
        return {**fallback, "estimated_level": lv, "weak_areas": strs("weak_areas"),
                "strong_areas": strs("strong_areas"), "message": str(d["message"]), "evaluated_by": "ai"}
    except Exception:
        return {**fallback, "weak_areas": [], "strong_areas": [], "evaluated_by": "rule"}


def suggest_materials(topic_name: str, level: int, search_hits: list[dict],
                      weak_areas: list[str] | None = None) -> list[dict]:
    """検索結果から教材候補を選ぶ。Gemini が使えなければ検索結果の上位をそのまま採用。"""
    if not search_hits:
        return []
    try:
        d = _json(
            f"学習トピック『{topic_name}』(目標 Lv{level})に適した教材を、次の候補から最大2件選び、"
            f"{_weak_text(weak_areas)}"
            f"想定学習時間(h)を付けて JSON 配列で出力。候補:{json.dumps(search_hits, ensure_ascii=False)} "
            '形式: [{"title":"","url":"","hours":3,"note":"一言"}] url は候補のものだけ使うこと。')
        urls = {h["url"] for h in search_hits}
        return [m for m in d if m.get("url") in urls]
    except Exception:
        return [{"title": h["title"], "url": h["url"], "hours": 3, "note": h.get("snippet", "")[:60]}
                for h in search_hits[:2]]
