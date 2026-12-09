"""SQLAlchemy engine, session factory and FastAPI dependency."""

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from . import config


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args)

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


def init_db(bind=None) -> None:
    from . import models  # noqa: F401  (register tables)

    bind = bind or engine
    Base.metadata.create_all(bind=bind)
    _upgrade(bind)


def _upgrade(bind) -> None:
    """Bring databases created by older versions up to date. Safe to run every startup.

    create_all() only creates missing tables; it never changes existing ones. Until the schema
    grows enough to justify Alembic, small changes are applied here.
    """
    if bind.dialect.name != "sqlite":
        return
    with bind.begin() as conn:
        indexes = {row[1]: row[2] for row in conn.exec_driver_sql("PRAGMA index_list('albums')")}
        # v0.1: artist+title had to be unique. Now the release year is part of what makes an
        # album distinct (two albums can share a name), so that index becomes non-unique.
        if indexes.get("ix_albums_match_key") == 1:
            conn.exec_driver_sql("DROP INDEX ix_albums_match_key")
            conn.exec_driver_sql("CREATE INDEX ix_albums_match_key ON albums (match_key)")
        if "uq_albums_match_key_year" not in indexes:
            conn.exec_driver_sql(
                "CREATE UNIQUE INDEX uq_albums_match_key_year ON albums (match_key, release_year)"
            )
