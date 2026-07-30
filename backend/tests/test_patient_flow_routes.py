import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from testcontainers.postgres import PostgresContainer

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.encounter import Encounter
from app.models.user import User, UserRole


@pytest.fixture(scope="module")
def engine():
    with PostgresContainer("timescale/timescaledb-ha:pg16") as postgres:
        db_url = postgres.get_connection_url().replace("postgresql+psycopg2://", "postgresql+psycopg://")
        eng = create_engine(db_url)
        Base.metadata.create_all(eng)
        yield eng


@pytest.fixture
def client(engine):
    TestSessionLocal = sessionmaker(bind=engine)

    def override_get_db():
        db = TestSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def auth_headers(engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    user = User(
        email="analyst2@hospital.org",
        hashed_password=hash_password("password123"),
        full_name="Data Analyst Two",
        role=UserRole.DATA_ANALYST,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user_id=user.user_id, role=user.role.value, department_id=None)
    yield {"Authorization": f"Bearer {token}"}
    db.query(Encounter).delete()
    db.delete(user)
    db.commit()
    db.close()


def test_sankey_requires_auth(client):
    response = client.get("/api/v1/patient-flow/sankey")
    assert response.status_code == 401


def test_sankey_returns_data(client, auth_headers, engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    db.add(Encounter(source_dataset="ed_overcrowding", arrival_mode="ambulance", triage_category="urgent", disposition="admitted"))
    db.commit()
    db.close()

    response = client.get("/api/v1/patient-flow/sankey", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_bottlenecks_returns_data(client, auth_headers):
    response = client.get("/api/v1/patient-flow/bottlenecks", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_cohorts_with_query_params(client, auth_headers, engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    db.add(Encounter(source_dataset="triage_systems", patient_type="pediatric", wait_triage_minutes=10))
    db.commit()
    db.close()

    response = client.get("/api/v1/patient-flow/cohorts?patient_type=pediatric", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["filtered_count"] == 1
