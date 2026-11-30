from datetime import date
from pydantic import BaseModel, Field


class Conditions(BaseModel):
    topic_id: str
    topic_name: str
    current_level: int = Field(ge=1, le=5)
    target_level: int = Field(ge=1, le=5)
    start_date: date
    end_date: date
    hours_per_day: float = Field(gt=0, le=16)
    excluded_weekdays: list[int] = [5, 6]  # 0=月 ... 6=日
    goal: str = ""
    weak_areas: list[str] = []  # スキル診断で判明した苦手分野(教材選定に反映)


class AvailabilityReq(BaseModel):
    start_date: date
    end_date: date
    hours_per_day: float = Field(gt=0, le=16)
    excluded_weekdays: list[int] = []
    current_level: int = 1
    target_level: int = 2


class DiagnosisAnswer(BaseModel):
    question_id: str
    choice: int  # 選択肢の index


class DiagnosisResultReq(BaseModel):
    topic_id: str
    topic_name: str = ""
    declared_level: int
    answers: list[DiagnosisAnswer]
    # AI 生成問題の場合に備え、問題本体も受け取って採点する
    questions: list[dict]
