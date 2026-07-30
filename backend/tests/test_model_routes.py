import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from testcontainers.postgres import PostgresContainer

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.model_registry import ModelRegistry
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


def _make_user_and_token(engine, role):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    user = User(
        email=f"{role.value}-{uuid.uuid4().hex[:8]}@hospital.org",
        hashed_password=hash_password("password123"),
        full_name=f"{role.value} User",
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user_id=user.user_id, role=user.role.value, department_id=None)
    db.close()
    return token


@pytest.fixture
def analyst_headers(engine):
    token = _make_user_and_token(engine, UserRole.DATA_ANALYST)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def ops_manager_headers(engine):
    token = _make_user_and_token(engine, UserRole.OPERATIONS_MANAGER)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def dev_model(engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    entry = ModelRegistry(
        model_name="icu_transfer_lightgbm",
        model_type="CLASSIFICATION",
        algorithm="LightGBM",
        version="1.0.0",
        status="DEVELOPMENT",
        artifact_path="models/icu_transfer_lightgbm_1.0.0.joblib",
        shap_baseline={"expected_value": 0.2},
        metrics={"auroc": 0.75},
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    entry_id = entry.model_id
    db.close()
    yield entry_id
    db = TestSessionLocal()
    db.query(ModelRegistry).filter(ModelRegistry.model_id == entry_id).delete()
    db.commit()
    db.close()


def test_list_models_requires_auth(client):
    response = client.get("/api/v1/models")
    assert response.status_code == 401


def test_list_models_returns_registry_entries(client, analyst_headers, dev_model):
    response = client.get("/api/v1/models", headers=analyst_headers)
    assert response.status_code == 200
    body = response.json()
    assert any(m["model_id"] == str(dev_model) for m in body)


def test_promote_requires_ops_manager_role(client, analyst_headers, dev_model):
    response = client.post(f"/api/v1/models/{dev_model}/promote", headers=analyst_headers)
    assert response.status_code == 403


def test_promote_succeeds_for_ops_manager(client, ops_manager_headers, dev_model):
    response = client.post(f"/api/v1/models/{dev_model}/promote", headers=ops_manager_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "PRODUCTION"
    assert body["promoted_at"] is not None


def test_promote_with_malformed_uuid_returns_422(client, ops_manager_headers):
    response = client.post("/api/v1/models/not-a-uuid/promote", headers=ops_manager_headers)
    assert response.status_code == 422


@pytest.fixture
def dev_model_missing_shap_baseline(engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    entry = ModelRegistry(
        model_name="icu_transfer_lightgbm",
        model_type="CLASSIFICATION",
        algorithm="LightGBM",
        version="1.0.1",
        status="DEVELOPMENT",
        artifact_path="models/icu_transfer_lightgbm_1.0.1.joblib",
        shap_baseline=None,
        metrics={"auroc": 0.75},
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    entry_id = entry.model_id
    db.close()
    yield entry_id
    db = TestSessionLocal()
    db.query(ModelRegistry).filter(ModelRegistry.model_id == entry_id).delete()
    db.commit()
    db.close()


def test_promote_with_null_shap_baseline_returns_422(client, ops_manager_headers, dev_model_missing_shap_baseline):
    response = client.post(
        f"/api/v1/models/{dev_model_missing_shap_baseline}/promote", headers=ops_manager_headers
    )
    assert response.status_code == 422
    body = response.json()
    assert "shap_baseline" in body["detail"]
