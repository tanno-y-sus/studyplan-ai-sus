from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import String, create_engine, event, inspect
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


# 切ると意味が壊れる列（長すぎるときは保存しない）
_DROP_IF_TOO_LONG = {"url", "syllabus_url"}


@event.listens_for(Session, "before_flush")
def _fit_string_lengths(session: Session, _ctx, _instances) -> None:
    """文字数の上限（String(n)）を超える値を、保存の直前に収める。

    SQLite は上限を無視するが、Docker の PostgreSQL は超えるとエラー（500）になる。
    AI や検索が返すタイトル・説明・カテゴリは長さが決まらないので、ここでまとめて切り詰める。
    URL は途中で切ると開けなくなるので、長すぎるものは空にする。
    """
    for obj in [*session.new, *session.dirty]:
        for attr in inspect(obj).mapper.column_attrs:
            col = attr.columns[0]
            limit = getattr(col.type, "length", None)
            if not isinstance(col.type, String) or not limit:
                continue
            value = getattr(obj, attr.key)
            if not isinstance(value, str) or len(value) <= limit:
                continue
            if attr.key in _DROP_IF_TOO_LONG and col.nullable:
                setattr(obj, attr.key, None)
            else:
                setattr(obj, attr.key, value[: limit - 1] + "…")


def make_engine(url: str):
    kwargs = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(url, **kwargs)


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
