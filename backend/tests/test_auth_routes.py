from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from testcontainers.postgres import PostgresContainer

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.user import User, UserRole


def _make_token(sub: str, token_type: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": sub,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm="HS256")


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
def seeded_user(engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    user = User(
        email="ops@hospital.org",
        hashed_password=hash_password("correct-password"),
        full_name="Ops Manager",
        role=UserRole.OPERATIONS_MANAGER,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    yield user
    db.query(AuditLog).filter(AuditLog.user_id == user.user_id).delete()
    db.delete(user)
    db.commit()
    db.close()


def test_login_with_correct_credentials_returns_tokens(client, seeded_user):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "ops@hospital.org", "password": "correct-password"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["token_type"] == "bearer"


def test_login_with_wrong_password_returns_401(client, seeded_user):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "ops@hospital.org", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_me_without_token_returns_401(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_me_with_valid_token_returns_user(client, seeded_user):
    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": "ops@hospital.org", "password": "correct-password"},
    )
    access_token = login_response.json()["access_token"]

    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == "ops@hospital.org"
    assert response.json()["role"] == "operations_manager"


def test_refresh_with_valid_refresh_token_returns_new_pair(client, seeded_user):
    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": "ops@hospital.org", "password": "correct-password"},
    )
    refresh_token = login_response.json()["refresh_token"]

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_refresh_with_garbage_token_returns_401(client):
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-token"})
    assert response.status_code == 401


def test_me_with_non_uuid_sub_returns_401_not_500(client):
    token = _make_token("not-a-uuid", "access")
    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


def test_refresh_with_non_uuid_sub_returns_401_not_500(client):
    token = _make_token("not-a-uuid", "refresh")
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": token})
    assert response.status_code == 401
