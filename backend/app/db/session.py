"""Database engine and session factory."""

import time
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

_engine: Engine | None = None
SessionLocal = sessionmaker(autoflush=False, autocommit=False, expire_on_commit=False)


def _sqlite_path(url: str) -> Path | None:
    if not url.startswith("sqlite:///"):
        return None
    raw = url.removeprefix("sqlite:///")
    if raw == ":memory:":
        return None
    return Path(raw)


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        url = get_settings().database_url
        path = _sqlite_path(url)
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        _engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
        SessionLocal.configure(bind=_engine)
    return _engine


def reset_engine() -> None:
    global _engine
    if _engine is not None:
        _engine.dispose()
    _engine = None


def init_db() -> None:
    from app.db import models

    last_error: OperationalError | None = None
    for attempt in range(15):
        try:
            models.Base.metadata.create_all(get_engine())
            _ensure_user_status_column()
            return
        except OperationalError as exc:
            last_error = exc
            if attempt == 14:
                break
            time.sleep(1)
    if last_error is not None:
        raise last_error


def _ensure_user_status_column() -> None:
    engine = get_engine()
    if engine.dialect.name != "sqlite":
        return
    with engine.begin() as connection:
        columns = [row[1] for row in connection.execute(text("PRAGMA table_info(users)"))]
        if columns and "status" not in columns:
            connection.execute(text("ALTER TABLE users ADD COLUMN status VARCHAR(32) DEFAULT 'active' NOT NULL"))


def reset_database() -> None:
    from app.db import models

    engine = get_engine()
    models.Base.metadata.drop_all(engine)
    models.Base.metadata.create_all(engine)
    _ensure_user_status_column()


def check_database() -> str:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return "ok"
    except Exception:
        return "error"


def get_db() -> Generator[Session, None, None]:
    get_engine()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
