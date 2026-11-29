import os
import sys

import pytest

os.environ["DATABASE_URL"] = "sqlite://"

from fastapi.testclient import TestClient

import app.models  # noqa: F401  # register tables on Base.metadata
from app.db import Base, SessionLocal, engine
from app.main import app


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    if "app.api.device" in sys.modules:
        sys.modules["app.api.device"]._pending_clean = False
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
