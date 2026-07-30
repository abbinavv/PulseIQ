import uuid
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from testcontainers.postgres import PostgresContainer

from app.core.config import settings
from app.core.security import create_refresh_token, decode_token, hash_password
from app.db.base import Base
from app.models.user import User, UserRole
from app.services.auth_service import authenticate_user, issue_tokens_for_user, refresh_access_token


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
def db_session():
    with PostgresContainer("timescale/timescaledb-ha:pg16") as postgres:
        db_url = postgres.get_connection_url().replace("postgresql+psycopg2://", "postgresql+psycopg://")
        engine = create_engine(db_url)
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            yield session


@pytest.fixture
def test_user(db_session):
    user = User(
        email="ops@hospital.org",
        hashed_password=hash_password("correct-password"),
        full_name="Ops Manager",
        role=UserRole.OPERATIONS_MANAGER,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    yield user

    from app.models.audit_log import AuditLog

    db_session.rollback()
    db_session.query(AuditLog).filter(AuditLog.user_id == user.user_id).delete()
    db_session.delete(user)
    db_session.commit()


def test_authenticate_user_succeeds_with_correct_password(db_session, test_user):
    result = authenticate_user(db_session, "ops@hospital.org", "correct-password")
    assert result is not None
    assert result.user_id == test_user.user_id


def test_authenticate_user_fails_with_wrong_password(db_session, test_user):
    result = authenticate_user(db_session, "ops@hospital.org", "wrong-password")
    assert result is None


def test_authenticate_user_fails_for_unknown_email(db_session):
    result = authenticate_user(db_session, "nobody@hospital.org", "whatever")
    assert result is None


def test_issue_tokens_for_user_writes_audit_log(db_session, test_user):
    from app.models.audit_log import AuditLog

    tokens = issue_tokens_for_user(db_session, test_user, ip_address="127.0.0.1")
    assert tokens.access_token
    assert tokens.refresh_token
    assert tokens.token_type == "bearer"

    log = (
        db_session.query(AuditLog)
        .filter(AuditLog.user_id == test_user.user_id, AuditLog.action == "login")
        .order_by(AuditLog.created_at.desc())
        .first()
    )
    assert log is not None
    assert log.ip_address == "127.0.0.1"


def test_refresh_access_token_issues_new_pair(db_session, test_user):
    refresh_token = create_refresh_token(user_id=test_user.user_id)
    new_tokens = refresh_access_token(db_session, refresh_token)

    payload = decode_token(new_tokens.access_token)
    assert payload["sub"] == str(test_user.user_id)
    assert payload["type"] == "access"


def test_refresh_access_token_rejects_access_token_used_as_refresh(db_session, test_user):
    from app.core.security import create_access_token

    access_token = create_access_token(user_id=test_user.user_id, role="operations_manager", department_id=None)

    with pytest.raises(ValueError):
        refresh_access_token(db_session, access_token)


def test_refresh_access_token_rejects_token_for_nonexistent_user(db_session):
    fake_refresh = create_refresh_token(user_id=uuid.uuid4())

    with pytest.raises(ValueError):
        refresh_access_token(db_session, fake_refresh)


def test_refresh_access_token_rejects_non_uuid_sub(db_session):
    malformed_refresh = _make_token("not-a-uuid", "refresh")

    with pytest.raises(ValueError):
        refresh_access_token(db_session, malformed_refresh)


def test_authenticate_user_writes_login_failed_audit_log_on_wrong_password(db_session, test_user):
    from app.models.audit_log import AuditLog

    result = authenticate_user(db_session, "ops@hospital.org", "wrong-password", ip_address="10.0.0.1")
    assert result is None

    log = (
        db_session.query(AuditLog)
        .filter(AuditLog.user_id == test_user.user_id, AuditLog.action == "login_failed")
        .order_by(AuditLog.created_at.desc())
        .first()
    )
    assert log is not None
    assert log.ip_address == "10.0.0.1"
