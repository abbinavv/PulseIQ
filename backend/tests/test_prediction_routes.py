import uuid

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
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


@pytest.fixture
def auth_headers(engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    user = User(
        email="predictor@hospital.org",
        hashed_password=hash_password("password123"),
        full_name="Predictor User",
        role=UserRole.DATA_ANALYST,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user_id=user.user_id, role=user.role.value, department_id=None)
    yield {"Authorization": f"Bearer {token}"}
    db.delete(user)
    db.commit()
    db.close()


@pytest.fixture
def production_los_model(engine, tmp_path, monkeypatch):
    rng = np.random.default_rng(1)
    n = 50
    X = pd.DataFrame(
        {
            "age": rng.integers(1, 90, n),
            "gender": pd.Categorical(rng.choice(["male", "female"], n)),
            "patient_type": pd.Categorical(rng.choice(["pediatric", "trauma"], n)),
            "arrival_mode": pd.Categorical(rng.choice(["ambulance", "walk-in"], n)),
            "triage_category": pd.Categorical(rng.choice(["urgent", "non-urgent"], n)),
            "wait_triage_minutes": rng.integers(1, 120, n),
            "wait_doctor_minutes": rng.integers(1, 300, n),
            "source_dataset": pd.Categorical(rng.choice(["ed_overcrowding", "triage_systems"], n)),
        }
    )
    y = rng.uniform(0.5, 20.0, n)
    model = lgb.LGBMRegressor(random_state=42, verbosity=-1)
    feature_columns = list(X.columns)
    categorical_columns = ["gender", "patient_type", "arrival_mode", "triage_category", "source_dataset"]
    model.fit(X, y, categorical_feature=categorical_columns)

    bundle_path = tmp_path / "los_model.joblib"
    joblib.dump({"model": model, "feature_columns": feature_columns, "categorical_columns": categorical_columns}, bundle_path)

    def fake_load_model_bundle(artifact_path):
        return joblib.load(bundle_path)

    monkeypatch.setattr("app.api.v1.predictions.load_model_bundle", fake_load_model_bundle)

    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    entry = ModelRegistry(
        model_name="los_prediction_lightgbm",
        model_type="REGRESSION",
        algorithm="LightGBM",
        version="1.0.0",
        status="PRODUCTION",
        artifact_path=str(bundle_path),
        shap_baseline={"expected_value": float(y.mean())},
        metrics={"r2": 0.5, "mae": 2.0},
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


def test_predict_los_requires_auth(client):
    response = client.post("/api/v1/predictions/los", json={})
    assert response.status_code == 401


def test_predict_los_returns_prediction_and_explanation(client, auth_headers, production_los_model):
    payload = {
        "age": 74,
        "gender": "female",
        "patient_type": "trauma",
        "arrival_mode": "ambulance",
        "triage_category": "urgent",
        "wait_triage_minutes": 15,
        "wait_doctor_minutes": 45,
        "source_dataset": "ed_overcrowding",
    }
    response = client.post("/api/v1/predictions/los", json=payload, headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert "prediction" in body
    assert "value_hours" in body["prediction"]
    assert "explanation" in body
    assert "top_features" in body["explanation"]


def test_predict_los_returns_200_when_all_optional_fields_null(client, auth_headers, production_los_model):
    payload = {"source_dataset": "ed_overcrowding"}
    response = client.post("/api/v1/predictions/los", json=payload, headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert "prediction" in body
    assert "value_hours" in body["prediction"]


def test_predict_los_returns_404_when_no_production_model(client, auth_headers):
    payload = {
        "age": 40, "gender": "male", "patient_type": None, "arrival_mode": "walk-in",
        "triage_category": "non-urgent", "wait_triage_minutes": 5, "wait_doctor_minutes": 20,
        "source_dataset": "ed_overcrowding",
    }
    response = client.post("/api/v1/predictions/los", json=payload, headers=auth_headers)
    assert response.status_code == 404


@pytest.fixture
def production_los_model_with_unreachable_storage(engine, monkeypatch):
    def fake_load_model_bundle(artifact_path):
        raise RuntimeError("R2 credentials are not configured. Set R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, and R2_BUCKET_NAME.")

    monkeypatch.setattr("app.api.v1.predictions.load_model_bundle", fake_load_model_bundle)

    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    entry = ModelRegistry(
        model_name="los_prediction_lightgbm",
        model_type="REGRESSION",
        algorithm="LightGBM",
        version="1.0.0",
        status="PRODUCTION",
        artifact_path="models/los_prediction_lightgbm_1.0.0.joblib",
        shap_baseline={"expected_value": 5.0},
        metrics={"r2": 0.5, "mae": 2.0},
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


def test_predict_los_returns_503_when_model_storage_unavailable(
    client, auth_headers, production_los_model_with_unreachable_storage
):
    payload = {
        "age": 40, "gender": "male", "patient_type": None, "arrival_mode": "walk-in",
        "triage_category": "non-urgent", "wait_triage_minutes": 5, "wait_doctor_minutes": 20,
        "source_dataset": "ed_overcrowding",
    }
    response = client.post("/api/v1/predictions/los", json=payload, headers=auth_headers)
    assert response.status_code == 503
    body = response.json()
    assert "R2 credentials are not configured" in body["detail"]


@pytest.fixture
def production_icu_model_with_unreachable_storage(engine, monkeypatch):
    def fake_load_model_bundle(artifact_path):
        raise RuntimeError("R2 credentials are not configured. Set R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, and R2_BUCKET_NAME.")

    monkeypatch.setattr("app.api.v1.predictions.load_model_bundle", fake_load_model_bundle)

    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    entry = ModelRegistry(
        model_name="icu_transfer_lightgbm",
        model_type="CLASSIFICATION",
        algorithm="LightGBM",
        version="1.0.0",
        status="PRODUCTION",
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


def test_predict_icu_transfer_returns_503_when_model_storage_unavailable(
    client, auth_headers, production_icu_model_with_unreachable_storage
):
    payload = {
        "age": 40, "gender": "male", "patient_type": None, "arrival_mode": "walk-in",
        "triage_category": "non-urgent", "wait_triage_minutes": 5, "wait_doctor_minutes": 20,
        "source_dataset": "ed_overcrowding",
    }
    response = client.post("/api/v1/predictions/icu-transfer", json=payload, headers=auth_headers)
    assert response.status_code == 503
    body = response.json()
    assert "R2 credentials are not configured" in body["detail"]
