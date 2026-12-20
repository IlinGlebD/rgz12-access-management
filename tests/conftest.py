from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.db import Base, engine, get_db
from app.main import app


@pytest.fixture
def client():
    # Каждый тест получает собственную пустую схему PostgreSQL.
    name = "test_" + uuid4().hex
    with engine.begin() as conn:
        conn.execute(CreateSchema(name))
    test_engine = create_engine(
        engine.url, connect_args={"options": f"-csearch_path={name}"}
    )

    def test_db():
        with Session(test_engine, expire_on_commit=False) as db:
            yield db

    try:
        Base.metadata.create_all(test_engine)
        app.dependency_overrides[get_db] = test_db
        with TestClient(app) as session:
            yield session
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()
        with engine.begin() as conn:
            conn.execute(DropSchema(name, cascade=True))
