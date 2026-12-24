from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import create_app


@pytest.fixture()
def client() -> Iterator[TestClient]:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    Base.metadata.drop_all(engine)


@pytest.fixture()
def sample_application() -> dict:
    return {
        "company": "Alluxi",
        "role": "Desarrollador Semi Senior Vue y C#",
        "platform": "Get on Board",
        "status": "sent",
        "modality": "remote",
        "salary_min": 1500,
        "salary_max": 2500,
        "currency": "USD",
        "url": "https://www.getonbrd.com/jobs/programming/alluxi",
        "notes": "Stack Microsoft: Vue 3 con TypeScript, C#/.NET, SQL Server y Azure DevOps. Trabajo remoto en Scrum.",
        "applied_on": "2026-12-23",
    }
