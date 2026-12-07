"""Gemini API（無料枠を想定）を使う AI。

- 結果は JSON で受け取り（responseMimeType=application/json）、Pydantic で形式を確認する
- 形式が違う・呼び出しに失敗した場合は AIError を出し、呼び出し側で作り直し（または警告）にする
- 送るのは単元名・レベル・日付・教材情報のみ。氏名などの個人情報は送らない
  （Gemini の無料枠では、送った内容が Google の製品改善に使われるため）
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.ai.base import AIError, AITooLong, AIUnavailable
from app.schemas import (
    AIReschedule,
    AISchedule,
    ExamSyllabus,
    MaterialSelection,
    RescheduleContext,
    ScheduleContext,
    SearchCandidate,
    SkillChecklist,
    TopicNormalization,
)

T = TypeVar("T", bound=BaseModel)

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

SYSTEM = (
    "あなたは社内のIT技術研修の学習計画を作るアシスタントです。"
    "必ず指定された JSON 形式だけを返してください。説明文やコードブロックは付けないでください。"
)


class GeminiAI:
    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        on_call: Callable[[], None] | None = None,
        client: httpx.Client | None = None,
        max_output_tokens: int = 32768,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.on_call = on_call  # 利用回数の記録（上限なら例外を出す）
        self.max_output_tokens = max_output_tokens
        # 期間が長いとスケジュールの回答に時間がかかるので、待ち時間を長めにする
        self.client = client or httpx.Client(timeout=120)

    # ------------------------------------------------------------------ 共通
    def _ask(self, prompt: str, model_cls: type[T]) -> T:
        if self.on_call:
            self.on_call()  # 1日の上限なら AILimitReached（AIUnavailable）を出す
        schema = json.dumps(model_cls.model_json_schema(), ensure_ascii=False)
        body = {
            "systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": f"{prompt}\n\n# 返す JSON の形式（JSON Schema）\n{schema}"}],
                }
            ],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.2,
                "maxOutputTokens": self.max_output_tokens,
            },
        }
        data = self._post(API_URL.format(model=self.model), body)
        text = extract_text(data)
        try:
            return model_cls.model_validate_json(text)
        except ValidationError as e:
            raise AIError(f"AI の回答が決まった形式ではありません: {e.error_count()}件の問題") from e

    def _post(self, url: str, body: dict) -> dict:
        try:
            res = self.client.post(url, json=body, headers={"x-goog-api-key": self.api_key})
        except httpx.HTTPError as e:
            raise AIUnavailable(
                "Gemini API に接続できません。ネットワーク（社内のプロキシなど）を確認してください"
            ) from e
        if res.status_code >= 400:
            raise AIUnavailable(http_error_message(res.status_code, self.model, _error_detail(res)))
        try:
            return res.json()
        except ValueError as e:
            raise AIError("Gemini API の回答を読み取れませんでした") from e

    # ------------------------------------------------------------------ 各処理
    def normalize_topic(self, text: str, kind: str = "skill") -> TopicNormalization:
        if kind == "exam":
            prompt = (
                "次の入力は、社員が対策したい資格試験の名前です。試験の正式名称（例：基本情報技術者試験）にそろえ、"
                "category は「資格試験」、IT関連の資格かどうかを is_it に答えてください。"
                "資格試験は試験全体を1つの単元として扱うので、too_broad は必ず false にしてください。\n"
                f"入力：{text}"
            )
            return self._ask(prompt, TopicNormalization)
        prompt = (
            "次の入力は、社員が学びたいと入力した単元名です。正式な名称にそろえ、カテゴリ（言語／データベース／"
            "クラウド／インフラ／フレームワーク／その他IT）、IT技術かどうか、前提となる単元を答えてください。"
            "範囲が広すぎる場合（例：AWS）は too_broad=true とし、絞り込み候補を suggestions に3つ入れてください。\n"
            f"入力：{text}"
        )
        return self._ask(prompt, TopicNormalization)

    def exam_areas(self, topic: str) -> ExamSyllabus:
        prompt = (
            f"資格試験「{topic}」の出題範囲を、公式のシラバス・出題範囲の分け方に沿って6〜15個の分野にしてください。\n"
            "- name：分野名（例：基本情報技術者試験なら「データベース」「ネットワーク」「セキュリティ」など）\n"
            "- description：その分野で学ぶ内容を1文で\n"
            "- weight：出題の比重（%。合計がおよそ100）\n"
            "- est_hours：その分野を一通り学ぶ目安の時間（その試験の合格に必要な学習時間の一般的な目安から配分）\n"
            "- syllabus_url：公式のシラバスや出題範囲のページの URL（確実に分かる場合だけ。不明なら null）"
        )
        return self._ask(prompt, ExamSyllabus)

    def skill_checklist(self, topic: str, category: str) -> SkillChecklist:
        prompt = (
            f"IT技術の単元「{topic}」（カテゴリ：{category}）について、学習者が自分のレベルを確かめるための"
            "「できること」を、易しい順に6〜8個作ってください。\n"
            "- 各項目は「〜できる」で終わる、具体的で確かめやすい1文（40文字程度まで）にする\n"
            "- 例（Java）：「変数・if文・for文を使って簡単なプログラムを書ける」「クラスとメソッドを自分で定義できる」\n"
            "- level は 1〜5 の目安：1=未経験でも分かる基本、2=概念を説明できる、3=手順どおりに使える、"
            "4=自力で構成・トラブル対応できる、5=設計・他の人に教えられる。1〜5 をまんべんなく含める"
        )
        return self._ask(prompt, SkillChecklist)

    def select_materials(
        self,
        topic: str,
        current_level: int,
        target_level: int,
        candidates: list[SearchCandidate],
        goals: list[str] | None = None,
        kind: str = "skill",
    ) -> MaterialSelection:
        listing = "\n".join(
            f"[{i}] 種類={c.type} 取得元={c.source} タイトル={c.title} URL={c.url} "
            f"動画の長さ(分)={c.duration_minutes} 抜粋={c.snippet[:300]}"
            for i, c in enumerate(candidates)
        )
        prompt = (
            f"単元「{topic}」を レベル{current_level} から レベル{target_level} に上げたい人向けに、"
            "次の候補から教材を最大3件選んでください（公式ドキュメントを必ず1件、日本語記事・動画はあれば1件ずつ）。"
            "公式ドキュメントには学ぶ節（sections）を目次に沿って提案し、各節の想定時間と対応レベルを付けてください。"
            "記事や動画に参考時間の記載・長さがあれば reference_hours と reference_basis に根拠を書いてください。"
            "最後に、学んだ内容を使う実践課題を1つ作ってください。\n"
            + (f"できるようになりたいこと：{' / '.join(goals)}\n" if goals else "")
            + (
                "これは資格試験の対策です。公式シラバス・過去問の解説サイト・解説動画を優先して選び、"
                "実践課題の代わりに「模擬試験（過去問を本番と同じ時間で解く）」を作ってください。\n"
                if kind == "exam"
                else ""
            )
            + "レベル：1=未経験 2=概念を説明できる 3=手順どおり使える 4=自力で構成・トラブル対応できる 5=設計・他者に教えられる\n"
            f"# 候補\n{listing}"
        )
        return self._ask(prompt, MaterialSelection)

    def generate_schedule(self, ctx: ScheduleContext) -> AISchedule:
        prompt = (
            "次の学習条件と教材から、学習スケジュールを作ってください。"
            "topics には単元ごとの目的・今できること（can_do）・できるようになりたいこと（goals）が入っています。"
            "教材の topic でどの単元の教材かが分かります。\n"
            "0. 単元が複数あるときは、前提関係（例：SQL を先に知っていると Python のデータ分析が楽）や目的・分量から、"
            "学ぶ順番と、1つずつ進めるか並行して進めるかを決め、strategy に理由と一緒に書く。"
            "単元ごとの合計時間を topic_allocation に入れる\n"
            "1. 教材の reference_hours（育成担当がレビューする参考時間）はそのまま materials に入れ、変えない。"
            "reference_hours が null の教材だけ、節の数と分量から推定し、根拠を reference_basis に書く。"
            "時間が足りないときは参考時間を変えずに、タスクの時間を減らすか dropped に入れる\n"
            "2. 学ぶ順番と重点を決め、理由を order_reason と focus に書く\n"
            "3. 時間が足りない場合は、目標レベルに必須ではない節から後回しにし、dropped に理由と一緒に書く\n"
            "4. 学習・復習・予備の時間を配分する（目安：学習75%・復習10%・予備15%。単元に合わせて調整してよい）\n"
            "5. available_dates の日だけを使い、各日の合計がその日の daily_hours（日ごとに学習できる時間）を超えないように日別のタスクを作る。"
            "復習（type=review）は学習の1〜3日後に入れる。教材ごとに material_id を付ける\n"
            "6. kind=exam（資格試験）の単元は、areas（出題範囲）の全分野を weight（比重）に応じて必ず入れ、"
            "各タスクの area に分野名を areas の name と同じ文字列で入れる。その単元のタスクは exam_date（試験日）より後に"
            "入れない。試験日前の2〜3割の期間に、過去問演習・模擬試験（type=exercise）と弱い分野の復習を入れる\n"
            "時間は 0.25 時間単位にしてください。\n"
            + COMPACT
            + _language_rule(ctx.language)
            + _feedback(ctx.feedback)
            + f"# 学習条件と教材\n{ctx.model_dump_json()}"
        )
        return self._ask(prompt, AISchedule)

    def reschedule(self, ctx: RescheduleContext) -> AIReschedule:
        prompt = (
            "学習が遅れています。未完了のタスク（pending_tasks）を、today 以降の available_dates に組み直してください。"
            "各日の合計はその日の daily_hours（日ごとに学習できる時間）を超えないこと。予備（buffer）は使ってよい。"
            "収まらないものは dropped に理由と一緒に書き、advice に本人へのひとことを書いてください。"
            "deadlines にある教材（資格試験）のタスクは、その date（試験日）より後に入れないでください。"
            "タスクの area はそのまま残してください。\n"
            + COMPACT
            + _language_rule(ctx.language)
            + _feedback(ctx.feedback)
            + f"# 状況\n{ctx.model_dump_json()}"
        )
        return self._ask(prompt, AIReschedule)


def http_error_message(status: int, model: str, detail: str = "") -> str:
    """Gemini API のエラーを、利用者が対処できる日本語の文にする。"""
    if status == 429:
        msg = "Gemini API の無料枠の上限に達しました（1分あたり・1日あたりの回数）。しばらく時間をおいてやり直してください"
    elif status == 404:
        msg = (
            f"Gemini のモデル「{model}」を使えません。古いモデルは新しいキー・プロジェクトでは使えないことがあります。"
            ".env の GEMINI_MODEL を新しいモデル（例：gemini-3.1-flash-lite）に変更してください"
        )
    elif status in (400, 401, 403):
        msg = "Gemini API キーが正しくないか、使えない状態です。.env の GEMINI_API_KEY を確認してください"
    elif status >= 500:
        msg = "Gemini 側で一時的な障害が起きています。しばらく時間をおいてやり直してください"
    else:
        msg = "Gemini API の呼び出しに失敗しました"
    suffix = f"（{status}" + (f"：{detail}" if detail else "") + "）"
    return msg + suffix


def _error_detail(res: httpx.Response) -> str:
    """Google が返したエラーの種類と説明文（英語。原因の特定に使う）。"""
    try:
        err = res.json()["error"]
    except (ValueError, KeyError, TypeError):
        return ""
    if not isinstance(err, dict):
        return ""
    status = str(err.get("status") or "")
    message = str(err.get("message") or "")[:200]
    return " ".join(x for x in (status, message) if x)


def extract_text(data: dict) -> str:
    """回答から本文を取り出す。考え中のメモ（thought）は除き、止められた理由があれば日本語で伝える。"""
    block = (data.get("promptFeedback") or {}).get("blockReason")
    if block:
        raise AIError(f"Gemini が質問への回答を止めました（理由：{block}）")
    candidates = data.get("candidates") or []
    if not candidates:
        raise AIError("Gemini から回答がありませんでした")
    cand = candidates[0]
    parts = (cand.get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    finish = cand.get("finishReason")
    if not text:
        if finish == "SAFETY":
            raise AIError("Gemini が安全上の理由で回答を止めました")
        raise AIError(f"Gemini の回答が空でした（{finish or '理由不明'}）")
    if finish == "MAX_TOKENS":
        raise AITooLong("Gemini の回答が長すぎて途中で切れました")
    return text


# 期間が長いと日別のタスクが多くなり、回答が長すぎて途中で切れることがある。回答を短く保つための指示
COMPACT = (
    "回答は短くしてください：同じ日の同じ教材・同じ種類の続きのタスクは1つにまとめる。"
    "title は30文字程度まで。reason・strategy・order_reason・focus などの説明は1〜2文。\n"
)


LANGUAGE_NAMES = {
    "ja": "日本語",
    "en": "English（英語）",
    "fr": "Français（フランス語）",
    "pt": "Português（ポルトガル語）",
    "zh": "中文（簡体字の中国語）",
    "ko": "한국어（韓国語）",
}


def _language_rule(language: str) -> str:
    """AI が書く文章の言語を指定する。指定しないと、入力が日本語でも英語で返ることがある。"""
    name = LANGUAGE_NAMES.get(language, LANGUAGE_NAMES["ja"])
    return (
        f"文章で書く項目はすべて {name} で書いてください"
        "（order_reason・focus・strategy・reference_basis・dropped の title と reason・advice・タスクの title）。"
        "日付・id・type・area・topic など、入力にある値はそのまま使い、翻訳しないでください。"
        "教材名や技術名の固有名詞は原文のままで構いません。\n"
    )


def _feedback(items: list[str]) -> str:
    if not items:
        return ""
    joined = "\n".join(f"- {i}" for i in items)
    return f"# 前回の結果の問題点（必ず直してください）\n{joined}\n"
