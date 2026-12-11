"""SQLAlchemy engine, session factory, FastAPI dependency, and schema migrations (Alembic)."""

from collections.abc import Iterator
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from . import config

ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"


class Base(DeclarativeBase):
    pass


def make_engine(url: str, **kwargs) -> Engine:
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args, **kwargs)

    if url.startswith("sqlite"):
        # SQLite ignores foreign keys unless asked; we rely on ON DELETE CASCADE.
        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _record):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()

    return engine


engine = make_engine(config.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def alembic_config(connection: Connection | None = None) -> Config:
    cfg = Config(str(ALEMBIC_INI))
    if connection is not None:
        cfg.attributes["connection"] = connection  # alembic/env.py uses it instead of opening its own
    return cfg


def init_db(bind: Engine | None = None) -> None:
    """Bring the database schema up to date: runs every Alembic migration not yet applied.

    Called on app startup and by bootstrap. A brand-new database is created from the
    migrations too (never from `create_all`), so the schema always matches what a migrated
    database would have.
    """
    from . import models  # noqa: F401  (register tables on Base.metadata)

    with (bind or engine).begin() as conn:
        command.upgrade(alembic_config(conn), "head")
