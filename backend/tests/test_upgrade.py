"""Databases created by earlier versions are upgraded in place on startup."""

from sqlalchemy import text

from app import database


def test_old_unique_name_index_is_relaxed(tmp_path):
    engine = database.make_engine(f"sqlite:///{tmp_path / 'old.db'}")
    with engine.begin() as conn:  # the v0.1 albums table, verbatim
        conn.exec_driver_sql(
            "CREATE TABLE albums (id INTEGER NOT NULL, artist VARCHAR(300) NOT NULL, title VARCHAR(300) NOT NULL, "
            "release_year INTEGER, match_key VARCHAR(700) NOT NULL, created_at DATETIME NOT NULL, PRIMARY KEY (id))"
        )
        conn.exec_driver_sql("CREATE UNIQUE INDEX ix_albums_match_key ON albums (match_key)")
        conn.exec_driver_sql(
            "INSERT INTO albums VALUES (1, 'Chanel Beads', 'Your Day Will Come', 2024, 'chanel beads|your day will come', '2026-01-01')"
        )

    database.init_db(engine)
    database.init_db(engine)  # running again is harmless

    insert = text(
        "INSERT INTO albums (artist, title, release_year, match_key, created_at) "
        "VALUES ('Chanel Beads', 'Your Day Will Come', :y, 'chanel beads|your day will come', '2026-01-01')"
    )
    with engine.begin() as conn:
        conn.execute(insert, {"y": 2026})  # allowed now
        indexes = {r[1]: r[2] for r in conn.exec_driver_sql("PRAGMA index_list('albums')")}
    assert indexes == {"ix_albums_match_key": 0, "uq_albums_match_key_year": 1}

    with engine.begin() as conn:
        try:
            conn.execute(insert, {"y": 2026})  # same name AND year: still rejected
        except Exception as e:
            assert "UNIQUE" in str(e)
        else:
            raise AssertionError("duplicate (name, year) was accepted")
