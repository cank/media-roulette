import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import database
from app.main import app


@pytest.fixture()
def client(monkeypatch):
    engine = database.make_engine("sqlite://")
    engine.pool = StaticPool(engine.pool._creator)  # one shared in-memory DB
    database.init_db(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def _get_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(database, "init_db", lambda bind=None: None)
    app.dependency_overrides[database.get_db] = _get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
