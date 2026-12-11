"""The Alembic migrations are the only way a schema gets created, so they must stay in step
with the models and be reversible."""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from app import database


def test_migrations_match_models(tmp_path):
    """`alembic upgrade head` must produce exactly the schema the models describe.

    Fails when a model changes without a migration: run
    `make migration MSG="describe the change"` and review the generated file.
    """
    engine = database.make_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    database.init_db(engine)
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"compare_type": True, "render_as_batch": True})
        diff = compare_metadata(ctx, database.Base.metadata)
    assert diff == [], f"models and migrations disagree: {diff}"


def test_upgrade_is_repeatable_and_reversible(tmp_path):
    engine = database.make_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    database.init_db(engine)
    database.init_db(engine)  # already at head: a no-op
    tables = set(inspect(engine).get_table_names())
    assert {"media_items", "sources", "appearances", "log_entries", "picks", "alembic_version"} <= tables

    with engine.begin() as conn:
        command.downgrade(database.alembic_config(conn), "base")
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}

    database.init_db(engine)
    assert set(inspect(engine).get_table_names()) == tables
