from datetime import date, datetime
from sqlalchemy import JSON, Date, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


class Plan(Base):
    __tablename__ = "plans"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    topic_id: Mapped[str] = mapped_column(String(100))
    topic_name: Mapped[str] = mapped_column(String(200))
    current_level: Mapped[int] = mapped_column(Integer)
    target_level: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    hours_per_day: Mapped[float] = mapped_column(Float)
    excluded_weekdays: Mapped[list] = mapped_column(JSON)
    goal: Mapped[str] = mapped_column(String(500), default="")
    proposal: Mapped[dict] = mapped_column(JSON)  # 教材・スケジュール一式
    # ready(学習開始前) | active(学習中)。「完了」は active かつ終了日経過で算出する
    status: Mapped[str] = mapped_column(String(20), default="ready")
    done_tasks: Mapped[list] = mapped_column(JSON, default=list)  # 完了済みタスクキー "日付:番号"
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
