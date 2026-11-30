import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./studyplan.db")
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate():
    """既存DBに後から追加した列を補う(簡易マイグレーション)。"""
    from sqlalchemy import inspect, text
    cols = {c["name"] for c in inspect(engine).get_columns("plans")}
    if "done_tasks" not in cols:
        with engine.begin() as con:
            con.execute(text("ALTER TABLE plans ADD COLUMN done_tasks JSON"))
