import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import database
from app.main import app


@pytest.fixture()
def session_factory():
    engine = database.make_engine("sqlite://")
    engine.pool = StaticPool(engine.pool._creator)  # one shared in-memory DB
    database.init_db(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture()
def db(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture()
def client(monkeypatch, session_factory):
    def _get_db():
        with session_factory() as session:
            yield session

    monkeypatch.setattr(database, "init_db", lambda bind=None: None)
    app.dependency_overrides[database.get_db] = _get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
