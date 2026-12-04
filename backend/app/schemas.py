"""API とAI のデータ形式（Pydantic）。"""

from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

TaskType = Literal["learn", "review", "exercise", "video", "buffer"]
TopicKind = Literal["skill", "exam"]
Purpose = Literal["exam", "work", "basics", "other"]
PURPOSE_LABEL = {"exam": "資格を取る", "work": "業務で使う", "basics": "基礎を知る", "other": "その他"}


# ---------------------------------------------------------------- AI の入出力


class SectionInfo(BaseModel):
    title: str
    est_hours: float
    level_from: int = 1
    level_to: int = 5


class MaterialInfo(BaseModel):
    """AI に渡す教材情報。氏名などの個人情報は含めない。"""

    material_id: int
    topic: str  # どの単元の教材か
    title: str
    type: str
    url: str | None = None
    supplementary: bool = False
    reference_hours: float | None = None  # 記載や動画の長さから分かった参考時間（不明なら None）
    reference_basis: str | None = None
    sections: list[SectionInfo] = Field(default_factory=list)


class ExamArea(BaseModel):
    """資格試験の出題範囲の1分野。"""

    name: str
    description: str = ""
    weight: float = Field(gt=0, le=100)  # 出題の比重（%）
    est_hours: float = Field(gt=0, le=500)  # 目安の学習時間


class ExamSyllabus(BaseModel):
    """AI が作る資格試験の出題範囲。"""

    areas: list[ExamArea] = Field(min_length=3, max_length=20)
    syllabus_url: str | None = None  # 公式シラバスなど（分かれば）


class TopicGoal(BaseModel):
    """単元ごとの目的・今できること・できるようになりたいこと（AI に渡す。個人情報は含めない）。

    資格試験（kind=exam）のときは、試験日と出題範囲（areas）を渡し、全分野を網羅させる。
    """

    topic: str
    kind: TopicKind = "skill"
    exam_date: dt.date | None = None
    areas: list[ExamArea] = Field(default_factory=list)
    purpose: str  # 資格を取る／業務で使う／基礎を知る／その他（＋メモ）
    can_do: list[str] = Field(default_factory=list)
    goals: list[str] = Field(default_factory=list)
    current_level: int  # チェックから計算した目安（1〜5）
    target_level: int


class ScheduleContext(BaseModel):
    """スケジュール作成のために AI に渡す情報（02-4「AI に渡す情報」）。複数の単元をまとめて渡す。"""

    topics: list[TopicGoal]
    start_date: dt.date
    end_date: dt.date
    hours_per_day: float  # 1日の最大（daily_hours がないときは毎日この時間）
    available_dates: list[dt.date]
    materials: list[MaterialInfo]
    daily_hours: dict[dt.date, float] = Field(default_factory=dict)  # 日ごとに学習できる時間
    feedback: list[str] = Field(default_factory=list)  # 作り直し時に伝える問題点
    language: str = "ja"  # AI が説明文を書く言語（画面で選ばれた言語）

    def hours_on(self, d: dt.date) -> float:
        """その日に学習できる時間（時間帯の入力から）。daily_hours がなければ毎日 hours_per_day。"""
        if self.daily_hours:
            return self.daily_hours.get(d, 0.0)
        return self.hours_per_day


class AITask(BaseModel):
    type: TaskType
    title: str
    hours: float
    material_id: int | None = None
    area: str | None = None  # 資格試験の分野名（出題範囲の name と同じ文字列）


class AIDay(BaseModel):
    date: dt.date
    tasks: list[AITask]


class AIMaterialTime(BaseModel):
    material_id: int
    reference_hours: float
    reference_basis: str


class AIDropped(BaseModel):
    title: str
    reason: str


class Allocation(BaseModel):
    learn: float
    review: float
    buffer: float


class TopicAllocation(BaseModel):
    topic: str
    hours: float


class AISchedule(BaseModel):
    """AI が返すスケジュール。この形式に沿っているかも確認対象。"""

    materials: list[AIMaterialTime]
    allocation: Allocation
    order_reason: str
    focus: str
    strategy: str = ""  # 複数単元の進め方（例：SQL を先に固めてから Python と並行）
    topic_allocation: list[TopicAllocation] = Field(default_factory=list)
    dropped: list[AIDropped] = Field(default_factory=list)
    days: list[AIDay]


class Deadline(BaseModel):
    """リスケで守る締め切り（資格試験の試験日）。この教材のタスクは date より後に入れない。"""

    topic: str
    date: dt.date
    material_ids: list[int]


class RescheduleContext(BaseModel):
    topic: str
    today: dt.date
    end_date: dt.date
    hours_per_day: float  # 1日の最大（daily_hours がないときは毎日この時間）
    available_dates: list[dt.date]
    pending_tasks: list[AITask]
    deadlines: list[Deadline] = Field(default_factory=list)
    daily_hours: dict[dt.date, float] = Field(default_factory=dict)  # 日ごとに学習できる時間
    feedback: list[str] = Field(default_factory=list)
    language: str = "ja"  # AI が説明文を書く言語（画面で選ばれた言語）

    def hours_on(self, d: dt.date) -> float:
        """その日に学習できる時間（時間帯の入力から）。daily_hours がなければ毎日 hours_per_day。"""
        if self.daily_hours:
            return self.daily_hours.get(d, 0.0)
        return self.hours_per_day


class AIReschedule(BaseModel):
    days: list[AIDay]
    dropped: list[AIDropped] = Field(default_factory=list)
    advice: str


class SkillItem(BaseModel):
    text: str  # 「〜できる」の形の具体的な文
    level: int = Field(ge=1, le=5)  # 1=未経験でも分かる … 5=設計・他者に教えられる


class SkillChecklist(BaseModel):
    """単元ごとの「できること」チェックリスト（易しい順に5〜8個）。"""

    items: list[SkillItem] = Field(min_length=3, max_length=10)


class TopicNormalization(BaseModel):
    name: str
    category: str
    is_it: bool
    prerequisites: list[str] = Field(default_factory=list)
    too_broad: bool = False
    suggestions: list[str] = Field(default_factory=list)


class SearchCandidate(BaseModel):
    title: str
    url: str
    snippet: str = ""
    source: str  # tavily / qiita / youtube / demo
    type: str  # official_doc / article / video / ...
    duration_minutes: float | None = None


class MaterialChoice(BaseModel):
    candidate_index: int
    reason: str
    sections: list[SectionInfo] = Field(default_factory=list)
    reference_hours: float | None = None
    reference_basis: str | None = None


class MaterialSelection(BaseModel):
    chosen: list[MaterialChoice]
    exercise_title: str
    exercise_description: str
    exercise_hours: float


# ---------------------------------------------------------------- API


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    role: str


class AdminUserOut(UserOut):
    email: str
    created_at: dt.datetime | None = None


class AuthConfigOut(BaseModel):
    allowed_email_domains: list[str]
    first_user: bool  # まだ誰も登録していない（次の登録者が管理者になる）
    min_password: int


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=1, max_length=200)


class LoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class PasswordChangeIn(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)


class RoleUpdateIn(BaseModel):
    role: Literal["member", "mentor", "admin"]


class TemporaryPasswordOut(BaseModel):
    password: str


class TopicSuggestion(BaseModel):
    name: str
    category: str
    in_catalog: bool


class ExamAreaOut(ExamArea):
    status: str = "ai_pending"


class ChecklistOut(BaseModel):
    topic: str  # そろえた単元名
    category: str
    kind: TopicKind = "skill"
    items: list[SkillItem] = Field(default_factory=list)  # 技術の単元
    # 目的ごとに最初からチェックを入れる「できるようになりたいこと」の目安（この level 以下）
    purpose_levels: dict[str, int] = Field(default_factory=dict)
    areas: list[ExamAreaOut] = Field(default_factory=list)  # 資格試験の出題範囲
    syllabus_url: str | None = None
    areas_reviewed: bool = False


class ExamAreasUpdate(BaseModel):
    areas: list[ExamArea] = Field(min_length=1, max_length=30)
    syllabus_url: str | None = Field(default=None, max_length=500)


class TopicGoalIn(BaseModel):
    topic: str = Field(min_length=1, max_length=200)
    kind: TopicKind = "skill"
    exam_date: dt.date | None = None  # 資格試験の試験日（未指定ならプランの終了日）
    purpose: Purpose = "work"
    purpose_note: str | None = Field(default=None, max_length=300)
    can_do: list[str] = Field(default_factory=list, max_length=20)
    goals: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _check(self) -> TopicGoalIn:
        if self.kind == "skill" and not self.goals:
            raise ValueError(f"「{self.topic}」のできるようになりたいことを1つ以上選んでください")
        return self


class TimeSlot(BaseModel):
    date: dt.date
    hour: int = Field(ge=0, le=23)
    minute: int = Field(ge=0, le=30, multiple_of=30)
    status: Literal["available", "unavailable", "working_hours"]


class PlanCreate(BaseModel):
    topics: list[TopicGoalIn] = Field(min_length=1, max_length=5)
    start_date: dt.date
    end_date: dt.date
    time_slots: list[TimeSlot] = Field(max_length=20000)  # 30分ごと（1年×48枠に収まる）

    @model_validator(mode="after")
    def _check(self) -> PlanCreate:
        names = [t.topic.strip().lower() for t in self.topics]
        if len(set(names)) != len(names):
            raise ValueError("同じ単元が2回入っています")
        if self.end_date <= self.start_date:
            raise ValueError("終了日は開始日より後にしてください")
        for t in self.topics:
            if t.kind == "exam" and t.exam_date and not (self.start_date < t.exam_date <= self.end_date):
                raise ValueError(
                    f"「{t.topic}」の試験日はプランの期間内（開始日の翌日〜終了日）にしてください"
                )
        if (self.end_date - self.start_date).days > 366:
            raise ValueError("期間は1年以内にしてください")
        if not self.time_slots:
            raise ValueError("時間スロットが指定されていません")
        for slot in self.time_slots:
            if not (self.start_date <= slot.date <= self.end_date):
                raise ValueError("時間スロットの日付がプランの期間内に収まっていません")
        return self

    def daily_hours(self) -> dict[dt.date, float]:
        """「利用可」の30分枠を日ごとに足した時間（同じ枠が重複していても1回だけ数える）。"""
        slots = {(s.date, s.hour, s.minute) for s in self.time_slots if s.status == "available"}
        out: dict[dt.date, float] = {}
        for d, _h, _m in slots:
            out[d] = out.get(d, 0.0) + 0.5
        return dict(sorted(out.items()))


class CalendarDay(BaseModel):
    date: dt.date
    workday: bool  # 会社の営業日（土日・祝日・年末年始以外）
    holiday: str | None = None  # 祝日名・年末年始


class AvailabilityOut(BaseModel):
    available_days: int  # 学習できる時間帯がある日の数
    excluded_days: int  # 期間内で学習しない日の数
    max_hours: float  # 学習できる時間の合計


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    date: dt.date
    title: str
    type: str
    planned_hours: float
    status: str
    actual_hours: float | None
    memo: str | None
    material_id: int | None
    area: str | None = None
    topic: str | None = None  # どの単元のタスクか（教材から）
    remainder_of_id: int | None = None


class TaskUpdateOut(BaseModel):
    task: TaskOut
    # 実績が予定より少なかったときに作った「残り」のタスク（画面はこのあとリスケ案を作る）
    remainder: TaskOut | None = None
    shortfall_hours: float = 0


class TaskUpdate(BaseModel):
    status: Literal["todo", "done", "skipped"] | None = None
    actual_hours: float | None = Field(default=None, ge=0, le=24)
    memo: str | None = Field(default=None, max_length=1000)


class MaterialOut(BaseModel):
    id: int
    topic: str
    title: str
    url: str | None
    type: str
    source: str
    status: str
    supplementary: bool
    url_check: str
    reference_hours: float
    reference_basis: str
    sections: list[str]


class AINoteOut(BaseModel):
    provider: str
    order_reason: str
    focus: str
    dropped: list[AIDropped]
    allocation: Allocation | None
    strategy: str = ""
    topic_allocation: list[TopicAllocation] = Field(default_factory=list)
    check_passed: bool
    check_issues: list[str]
    retries: int


class AreaProgress(BaseModel):
    name: str
    weight: float
    planned_hours: float
    done_hours: float


class PlanTopicOut(BaseModel):
    name: str
    kind: str = "skill"
    exam_date: dt.date | None = None
    areas: list[AreaProgress] = Field(default_factory=list)  # 資格試験の分野ごとの時間と進み具合
    purpose: str
    purpose_label: str
    purpose_note: str | None
    can_do: list[str]
    goals: list[str]
    current_level: int
    target_level: int
    planned_hours: float = 0
    done_hours: float = 0
    percent: int = 0


class PlanOut(BaseModel):
    id: int
    user_id: int
    user_name: str
    topic: str  # 単元名をつなげたもの（例：Java ＋ SQL）
    topics: list[PlanTopicOut]
    start_date: dt.date
    end_date: dt.date
    hours_per_day: float  # 学習できる時間がいちばん多い日の時間
    daily_hours: dict[dt.date, float]
    status: str
    warnings: list[str]
    availability: AvailabilityOut
    materials: list[MaterialOut]
    ai_note: AINoteOut | None
    tasks: list[TaskOut]
    progress: dict


class PlanSummary(BaseModel):
    id: int
    topic: str
    topics: list[PlanTopicOut]
    start_date: dt.date
    end_date: dt.date
    hours_per_day: float
    status: str
    progress: dict


class RescheduleRequest(BaseModel):
    today: dt.date | None = None


class RescheduleChange(BaseModel):
    title: str
    hours: float
    from_date: dt.date | None
    to_date: dt.date


class ReschedulePreview(BaseModel):
    today: dt.date
    pending_hours: float
    remaining_days: int
    changes: list[RescheduleChange]
    dropped: list[AIDropped]
    advice: str
    check_passed: bool
    check_issues: list[str]
    days: list[AIDay]


class ReviewDecision(BaseModel):
    comment: str | None = Field(default=None, max_length=1000)


class UsageOut(BaseModel):
    provider: str
    period: str
    count: int
    limit: int


class AIStatusOut(BaseModel):
    """今使っている AI（S03・S08 に表示）。"""

    provider: str  # gemini / demo
    model: str | None
    configured: str  # .env の AI_PROVIDER の値
    reason: str
    today_count: int | None = None  # Gemini の今日の利用回数（アプリで数えている分）
    daily_limit: int | None = None
    search: list[str] = []  # 教材探しに使う検索（demo / tavily / qiita / youtube）
    search_missing: list[str] = []  # 設定にあるがキーがなくて使えない検索
