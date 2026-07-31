# Phase 3: Predictive Analytics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build two real, honestly-scoped predictive models (Length of Stay regression, ICU-transfer-at-intake classification) on Phase 2's real ED encounter data, complete with a model registry, SHAP explainability, prediction API endpoints, and two frontend pages for making and explaining predictions.

**Architecture:** A `model_registry` table (Alembic migration) tracks trained model metadata. `model_storage.py` wraps boto3 against Cloudflare R2 (S3-compatible) for artifact upload/download. `model_training.py` is a one-time script (parallel to Phase 2's `dataset_import.py`) that trains both LightGBM models against real `encounters` data, computes a SHAP baseline, uploads artifacts, and registers them. `explanation_service.py` loads a production model and produces SHAP-based feature-contribution breakdowns per prediction. New FastAPI routes expose predictions and model management; two new Next.js pages let a user submit inputs and see predictions with SHAP explanations.

**Tech Stack:** LightGBM, SHAP, boto3 (S3-compatible client for Cloudflare R2), joblib, SQLAlchemy 2.0, Alembic, FastAPI, pytest + Testcontainers, Next.js App Router, `echarts-for-react`.

## Global Constraints

- All new API routes live under `/api/v1/...`, mounted via the existing `app/api/v1/router.py` pattern.
- All new routes require authentication via the existing `Depends(get_current_user)` dependency. The promote endpoint additionally requires `Depends(require_role(UserRole.OPERATIONS_MANAGER, UserRole.SYSTEM_ADMIN))` — both already exist in `app/api/deps.py` and `app/models/user.py`, do not redefine them.
- `model_registry.model_type` must be exactly `'REGRESSION'` or `'CLASSIFICATION'`. `model_registry.status` must be exactly one of `'DEVELOPMENT'`, `'STAGING'`, `'PRODUCTION'`, `'DEPRECATED'`, `'RETIRED'`. Both enforced by CHECK constraints.
- Only one `model_registry` row may have `status='PRODUCTION'` per distinct `model_name` at a time — enforced at the application layer (the promote operation), not a DB constraint, since deprecating the old row and activating the new one happens as one transaction.
- Every `created_at`/`promoted_at` timestamp column uses `DateTime(timezone=True)`, never a naive `DateTime` — matches the Phase 1 hardening fix applied project-wide.
- `disposition = 'icu'` is the confirmed real value for the ICU-transfer classification target (verified against live imported data: 646 rows across both source datasets — 408 from `ed_overcrowding`, 238 from `triage_systems` — confirming it's a genuine cross-source signal, not a single-dataset artifact). Do not re-derive or guess this value.
- `length_of_stay_hours` must NEVER be used as an input feature for the ICU-transfer classifier — it leaks outcome-adjacent information (LOS and disposition are determined together). It IS the target for the LOS regressor.
- Cloudflare R2 credentials (`R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`) are NOT yet provisioned — they are placeholders in `.env.example`. Code that touches R2 must fail with a clear, actionable error message when these are unset, never silently skip the upload or fall back to a different storage without saying so.
- Never add a "Co-Authored-By" trailer or any co-author line to any commit message. Plain commit messages only.
- Backend tests use Testcontainers against a real ephemeral Postgres (`timescale/timescaledb-ha:pg16`) — no mocked DB layer. Use the `postgresql+psycopg2://` → `postgresql+psycopg://` URL replacement (not `postgresql://` → `postgresql+psycopg://`) when connecting to a Testcontainers instance.
- `uv` is at `/Users/main/.local/bin/uv`, not on default PATH. `pnpm` is installed globally. Docker Compose's postgres+redis services must be running for backend tests. Run all backend commands from `backend/`, all frontend commands from `frontend/`.

---

## Task 1: Model Registry Table + Migration

**Files:**
- Create: `backend/app/models/model_registry.py`
- Modify: `backend/app/models/__init__.py`
- Create: `backend/alembic/versions/0003_model_registry.py`
- Create: `backend/tests/test_model_registry_model.py`

**Interfaces:**
- Consumes: `app.db.base.Base` (existing), `app.models.user.User` (existing, for the `promoted_by` FK)
- Produces: `app.models.model_registry.ModelRegistry` (columns: `model_id: uuid.UUID`, `model_name: str`, `model_type: str`, `algorithm: str`, `version: str`, `status: str`, `training_dataset_hash: str | None`, `training_row_count: int | None`, `hyperparameters: dict | None`, `metrics: dict | None`, `artifact_path: str`, `shap_baseline: dict | None`, `created_at: datetime`, `promoted_at: datetime | None`, `promoted_by: uuid.UUID | None`). These exact column names/types are relied on by every later task.

- [ ] **Step 1: Write the failing test**

`backend/tests/test_model_registry_model.py`:
```python
import uuid

from app.models.model_registry import ModelRegistry


def test_model_registry_has_expected_columns():
    entry = ModelRegistry(
        model_name="los_prediction_lightgbm",
        model_type="REGRESSION",
        algorithm="LightGBM",
        version="1.0.0",
        status="DEVELOPMENT",
        training_dataset_hash="abc123",
        training_row_count=16000,
        hyperparameters={"num_leaves": 31},
        metrics={"r2": 0.72, "mae": 1.3},
        artifact_path="models/los_prediction_lightgbm_1.0.0.joblib",
        shap_baseline={"expected_value": 5.2},
    )
    assert entry.model_name == "los_prediction_lightgbm"
    assert entry.model_type == "REGRESSION"
    assert entry.status == "DEVELOPMENT"
    assert entry.hyperparameters == {"num_leaves": 31}
    assert entry.metrics == {"r2": 0.72, "mae": 1.3}
    assert entry.promoted_at is None
    assert entry.promoted_by is None


def test_model_registry_accepts_classification_type():
    entry = ModelRegistry(
        model_name="icu_transfer_lightgbm",
        model_type="CLASSIFICATION",
        algorithm="LightGBM",
        version="1.0.0",
        status="PRODUCTION",
        artifact_path="models/icu_transfer_lightgbm_1.0.0.joblib",
        metrics={"auroc": 0.81, "precision": 0.6, "recall": 0.55},
    )
    assert entry.model_type == "CLASSIFICATION"
    assert entry.metrics["auroc"] == 0.81
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd backend && export PATH="$HOME/.local/bin:$PATH" && uv run pytest tests/test_model_registry_model.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.models.model_registry'`.

- [ ] **Step 3: Write `app/models/model_registry.py`**

```python
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ModelRegistry(Base):
    __tablename__ = "model_registry"
    __table_args__ = (
        CheckConstraint(
            "model_type IN ('REGRESSION', 'CLASSIFICATION')",
            name="chk_model_type",
        ),
        CheckConstraint(
            "status IN ('DEVELOPMENT', 'STAGING', 'PRODUCTION', 'DEPRECATED', 'RETIRED')",
            name="chk_model_status",
        ),
    )

    model_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    model_name: Mapped[str] = mapped_column(String, nullable=False)
    model_type: Mapped[str] = mapped_column(String, nullable=False)
    algorithm: Mapped[str] = mapped_column(String, nullable=False)
    version: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="DEVELOPMENT")
    training_dataset_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    training_row_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hyperparameters: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    metrics: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    artifact_path: Mapped[str] = mapped_column(String, nullable=False)
    shap_baseline: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    promoted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    promoted_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True
    )
```

- [ ] **Step 4: Update `app/models/__init__.py`** to re-export the new model

```python
from app.models.audit_log import AuditLog
from app.models.department import Department
from app.models.encounter import Encounter
from app.models.model_registry import ModelRegistry
from app.models.patient import Patient
from app.models.user import User, UserRole

__all__ = ["AuditLog", "Department", "Encounter", "ModelRegistry", "Patient", "User", "UserRole"]
```

- [ ] **Step 5: Run test to verify it passes**

```bash
uv run pytest tests/test_model_registry_model.py -v
```

Expected: PASS — `2 passed`.

- [ ] **Step 6: Generate the Alembic migration**

```bash
uv run alembic revision --autogenerate -m "add model registry table"
mv alembic/versions/*_add_model_registry_table.py alembic/versions/0003_model_registry.py
```

- [ ] **Step 7: Manually review the generated migration file** — open `alembic/versions/0003_model_registry.py` and verify: `created_at`/`promoted_at` use `sa.DateTime(timezone=True)` (not bare `sa.DateTime()`), both CHECK constraints (`chk_model_type`, `chk_model_status`) are present with the exact values from Step 3, the `promoted_by` foreign key has `ondelete="SET NULL"` (matching `audit_logs.user_id`'s established pattern from Phase 1's hardening fix). Fix any discrepancy directly in this file before proceeding.

- [ ] **Step 8: Apply the migration to the local dev database**

```bash
uv run alembic upgrade head
```

Expected: output ending in `Running upgrade 0002 -> 0003, add model registry table`.

- [ ] **Step 9: Verify the table exists**

```bash
docker compose exec postgres psql -U pulseiq -d pulseiq -c "\d model_registry"
```

Expected: shows all 14 columns with correct types, both CHECK constraints listed.

- [ ] **Step 10: Run the full backend test suite to check for regressions**

```bash
uv run pytest -v
```

Expected: all existing tests plus the 2 new ones pass.

- [ ] **Step 11: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add backend/app/models/model_registry.py backend/app/models/__init__.py
git add backend/alembic/versions/0003_model_registry.py backend/tests/test_model_registry_model.py
git commit -m "feat: add ModelRegistry model and migration"
```

---

## Task 2: R2 Artifact Storage Wrapper

**Files:**
- Create: `backend/app/services/model_storage.py`
- Modify: `backend/app/core/config.py`
- Modify: `backend/.env.example`
- Create: `backend/tests/test_model_storage.py`

**Interfaces:**
- Consumes: `app.core.config.settings` (existing, extended with R2 fields in this task)
- Produces: `upload_model_artifact(local_path: str, object_key: str) -> None` (raises `RuntimeError` with a clear message if R2 credentials are unset); `download_model_artifact(object_key: str, local_path: str) -> None` (same error behavior); `get_r2_client()` (internal helper, not required by other tasks directly, but its error-raising behavior is what Tasks 4 and 6 rely on when credentials are absent).

- [ ] **Step 1: Add the `boto3` dependency**

```bash
cd backend && export PATH="$HOME/.local/bin:$PATH" && uv add boto3
```

Expected: `pyproject.toml` and `uv.lock` updated.

- [ ] **Step 2: Write the failing tests** (these test the error-handling behavior when credentials are absent — they do NOT require real R2 credentials or network access, since real credentials aren't provisioned yet per the Global Constraints)

`backend/tests/test_model_storage.py`:
```python
import pytest

from app.services.model_storage import download_model_artifact, upload_model_artifact


def test_upload_raises_clear_error_when_credentials_unset(monkeypatch, tmp_path):
    monkeypatch.setattr("app.core.config.settings.r2_endpoint_url", None)
    monkeypatch.setattr("app.core.config.settings.r2_access_key_id", None)
    monkeypatch.setattr("app.core.config.settings.r2_secret_access_key", None)
    monkeypatch.setattr("app.core.config.settings.r2_bucket_name", None)

    local_file = tmp_path / "model.joblib"
    local_file.write_text("fake model bytes")

    with pytest.raises(RuntimeError, match="R2 credentials are not configured"):
        upload_model_artifact(str(local_file), "models/test_model_1.0.0.joblib")


def test_download_raises_clear_error_when_credentials_unset(monkeypatch, tmp_path):
    monkeypatch.setattr("app.core.config.settings.r2_endpoint_url", None)
    monkeypatch.setattr("app.core.config.settings.r2_access_key_id", None)
    monkeypatch.setattr("app.core.config.settings.r2_secret_access_key", None)
    monkeypatch.setattr("app.core.config.settings.r2_bucket_name", None)

    local_path = tmp_path / "downloaded_model.joblib"

    with pytest.raises(RuntimeError, match="R2 credentials are not configured"):
        download_model_artifact("models/test_model_1.0.0.joblib", str(local_path))
```

- [ ] **Step 3: Run tests to verify they fail**

```bash
uv run pytest tests/test_model_storage.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.model_storage'`.

- [ ] **Step 4: Add R2 config fields to `app/core/config.py`** — read the existing file first to see its current structure, then add these fields to the `Settings` class (keep every existing field unchanged, only add these new ones):

```python
    r2_endpoint_url: str | None = None
    r2_access_key_id: str | None = None
    r2_secret_access_key: str | None = None
    r2_bucket_name: str | None = None
```

- [ ] **Step 5: Add placeholder R2 config to `backend/.env.example`** — read the existing file first, then append:

```bash

# Cloudflare R2 (S3-compatible object storage for trained model artifacts)
# Create a bucket and API token at https://dash.cloudflare.com -> R2, then fill these in.
# Required before running `python -m app.services.model_training` to completion.
R2_ENDPOINT_URL=
R2_ACCESS_KEY_ID=
R2_SECRET_ACCESS_KEY=
R2_BUCKET_NAME=
```

- [ ] **Step 6: Write `app/services/model_storage.py`**

```python
import boto3

from app.core.config import settings


def _require_r2_credentials() -> None:
    missing = [
        name
        for name, value in [
            ("R2_ENDPOINT_URL", settings.r2_endpoint_url),
            ("R2_ACCESS_KEY_ID", settings.r2_access_key_id),
            ("R2_SECRET_ACCESS_KEY", settings.r2_secret_access_key),
            ("R2_BUCKET_NAME", settings.r2_bucket_name),
        ]
        if not value
    ]
    if missing:
        raise RuntimeError(
            "R2 credentials are not configured. Missing environment variable(s): "
            f"{', '.join(missing)}. Set these in backend/.env before uploading or "
            "downloading model artifacts — see backend/.env.example for the required keys."
        )


def get_r2_client():
    _require_r2_credentials()
    return boto3.client(
        "s3",
        endpoint_url=settings.r2_endpoint_url,
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
    )


def upload_model_artifact(local_path: str, object_key: str) -> None:
    client = get_r2_client()
    client.upload_file(local_path, settings.r2_bucket_name, object_key)


def download_model_artifact(object_key: str, local_path: str) -> None:
    client = get_r2_client()
    client.download_file(settings.r2_bucket_name, object_key, local_path)
```

- [ ] **Step 7: Run tests to verify they pass**

```bash
uv run pytest tests/test_model_storage.py -v
```

Expected: PASS — `2 passed`.

- [ ] **Step 8: Commit**

```bash
git add backend/pyproject.toml backend/uv.lock backend/app/services/model_storage.py
git add backend/app/core/config.py backend/.env.example backend/tests/test_model_storage.py
git commit -m "feat: add R2 artifact storage wrapper with clear error on missing credentials"
```

---

## Task 3: Feature Engineering & LightGBM Model Training

**Files:**
- Create: `backend/app/services/model_training.py`
- Create: `backend/tests/test_model_training.py`

**Interfaces:**
- Consumes: `app.models.encounter.Encounter` (existing, from Phase 2), `app.models.patient.Patient` (existing), `app.services.model_storage.upload_model_artifact` (Task 2), `app.models.model_registry.ModelRegistry` (Task 1)
- Produces: `build_feature_dataframe(db: Session) -> pandas.DataFrame` (one row per encounter with columns: `age`, `gender`, `patient_type`, `arrival_mode`, `triage_category`, `wait_triage_minutes`, `wait_doctor_minutes`, `source_dataset`, `length_of_stay_hours`, `is_icu_transfer` — the last is an engineered binary column derived from `disposition == 'icu'`); `train_los_model(df: pandas.DataFrame) -> tuple[lightgbm.LGBMRegressor, dict]` (returns the fitted model and an evaluation metrics dict `{"r2": float, "mae": float}`); `train_icu_transfer_model(df: pandas.DataFrame) -> tuple[lightgbm.LGBMClassifier, dict]` (returns fitted model and `{"auroc": float, "precision": float, "recall": float}`); `train_and_register_all_models(db: Session) -> list[uuid.UUID]` (orchestrates the full pipeline, returns the `model_id`s of the two newly-registered rows).

- [ ] **Step 1: Add ML dependencies**

```bash
cd backend && export PATH="$HOME/.local/bin:$PATH" && uv add lightgbm scikit-learn pandas joblib
```

Expected: `pyproject.toml` and `uv.lock` updated with `lightgbm`, `scikit-learn`, `pandas`, `joblib`.

- [ ] **Step 2: Write the failing tests** (test the pure feature-engineering and training functions directly against small in-memory DataFrames — no DB/Testcontainers needed for these, since `build_feature_dataframe` is the only DB-touching function and it's tested separately in Step 2b below with Testcontainers)

`backend/tests/test_model_training.py`:
```python
import pandas as pd
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from testcontainers.postgres import PostgresContainer

from app.db.base import Base
from app.models.encounter import Encounter
from app.models.patient import Patient
from app.services.model_training import (
    build_feature_dataframe,
    train_icu_transfer_model,
    train_los_model,
)


def _sample_dataframe(n: int = 200) -> pd.DataFrame:
    import numpy as np

    rng = np.random.default_rng(42)
    return pd.DataFrame(
        {
            "age": rng.integers(1, 90, n),
            "gender": rng.choice(["male", "female"], n),
            "patient_type": rng.choice(["pediatric", "trauma", None], n),
            "arrival_mode": rng.choice(["ambulance", "walk-in", None], n),
            "triage_category": rng.choice(["urgent", "non-urgent", "emergent"], n),
            "wait_triage_minutes": rng.integers(1, 120, n),
            "wait_doctor_minutes": rng.integers(1, 300, n),
            "source_dataset": rng.choice(["ed_overcrowding", "triage_systems"], n),
            "length_of_stay_hours": rng.uniform(0.5, 20.0, n),
            "is_icu_transfer": rng.choice([0, 1], n, p=[0.9, 0.1]),
        }
    )


def test_train_los_model_returns_fitted_model_and_metrics():
    df = _sample_dataframe()
    model, metrics = train_los_model(df)

    assert model is not None
    assert "r2" in metrics
    assert "mae" in metrics
    assert isinstance(metrics["mae"], float)

    prediction = model.predict(df.drop(columns=["length_of_stay_hours", "is_icu_transfer"]).head(1))
    assert len(prediction) == 1


def test_train_icu_transfer_model_returns_fitted_model_and_metrics():
    df = _sample_dataframe()
    model, metrics = train_icu_transfer_model(df)

    assert model is not None
    assert "auroc" in metrics
    assert "precision" in metrics
    assert "recall" in metrics

    feature_cols = df.drop(columns=["length_of_stay_hours", "is_icu_transfer"])
    prediction = model.predict_proba(feature_cols.head(1))
    assert prediction.shape == (1, 2)


@pytest.fixture(scope="module")
def engine():
    with PostgresContainer("timescale/timescaledb-ha:pg16") as postgres:
        db_url = postgres.get_connection_url().replace("postgresql+psycopg2://", "postgresql+psycopg://")
        eng = create_engine(db_url)
        Base.metadata.create_all(eng)
        yield eng


@pytest.fixture
def db_session(engine):
    session = Session(engine)
    yield session
    session.query(Encounter).delete()
    session.query(Patient).delete()
    session.commit()
    session.close()


def test_build_feature_dataframe_derives_is_icu_transfer_from_disposition(db_session):
    db_session.add_all(
        [
            Encounter(
                source_dataset="ed_overcrowding",
                age=None,
                disposition="icu",
                length_of_stay_hours=5.0,
                wait_triage_minutes=10,
                wait_doctor_minutes=20,
            ),
            Encounter(
                source_dataset="ed_overcrowding",
                disposition="discharged",
                length_of_stay_hours=2.0,
                wait_triage_minutes=5,
                wait_doctor_minutes=15,
            ),
        ]
    )
    db_session.commit()

    df = build_feature_dataframe(db_session)

    assert len(df) == 2
    assert set(df["is_icu_transfer"]) == {0, 1}
    icu_row = df[df["is_icu_transfer"] == 1].iloc[0]
    assert icu_row["length_of_stay_hours"] == 5.0
```

Note: `Encounter` has no `age` column directly (age lives on `Patient`) — remove that invalid kwarg from the test's first `Encounter(...)` call before running; `age`/`gender` are joined in from the `patients` table via `patient_id`, which is `None` for these directly-created test rows, so both engineered rows will have `age=None`/`gender=None`, which is fine for this test's assertions (it only checks `is_icu_transfer` derivation and row count, not demographics).

- [ ] **Step 3: Run tests to verify they fail**

```bash
uv run pytest tests/test_model_training.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.model_training'`.

- [ ] **Step 4: Write `app/services/model_training.py`**

```python
import uuid
from datetime import datetime, timezone

import lightgbm as lgb
import pandas as pd
from sklearn.metrics import mean_absolute_error, precision_score, r2_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sqlalchemy.orm import Session

from app.models.encounter import Encounter
from app.models.patient import Patient

FEATURE_COLUMNS = [
    "age",
    "gender",
    "patient_type",
    "arrival_mode",
    "triage_category",
    "wait_triage_minutes",
    "wait_doctor_minutes",
    "source_dataset",
]

CATEGORICAL_COLUMNS = ["gender", "patient_type", "arrival_mode", "triage_category", "source_dataset"]


def build_feature_dataframe(db: Session) -> pd.DataFrame:
    rows = (
        db.query(
            Patient.age,
            Patient.gender,
            Encounter.patient_type,
            Encounter.arrival_mode,
            Encounter.triage_category,
            Encounter.wait_triage_minutes,
            Encounter.wait_doctor_minutes,
            Encounter.source_dataset,
            Encounter.length_of_stay_hours,
            Encounter.disposition,
        )
        .outerjoin(Patient, Encounter.patient_id == Patient.patient_id)
        .all()
    )

    df = pd.DataFrame(
        rows,
        columns=[
            "age",
            "gender",
            "patient_type",
            "arrival_mode",
            "triage_category",
            "wait_triage_minutes",
            "wait_doctor_minutes",
            "source_dataset",
            "length_of_stay_hours",
            "disposition",
        ],
    )
    df["is_icu_transfer"] = (df["disposition"] == "icu").astype(int)
    df = df.drop(columns=["disposition"])

    for col in CATEGORICAL_COLUMNS:
        df[col] = df[col].astype("category")

    return df


def train_los_model(df: pd.DataFrame) -> tuple[lgb.LGBMRegressor, dict]:
    X = df[FEATURE_COLUMNS]
    y = df["length_of_stay_hours"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=df["source_dataset"]
    )

    model = lgb.LGBMRegressor(random_state=42, verbosity=-1)
    model.fit(X_train, y_train, categorical_feature=CATEGORICAL_COLUMNS)

    predictions = model.predict(X_test)
    metrics = {
        "r2": float(r2_score(y_test, predictions)),
        "mae": float(mean_absolute_error(y_test, predictions)),
    }
    return model, metrics


def train_icu_transfer_model(df: pd.DataFrame) -> tuple[lgb.LGBMClassifier, dict]:
    X = df[FEATURE_COLUMNS]
    y = df["is_icu_transfer"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=df["source_dataset"]
    )

    model = lgb.LGBMClassifier(random_state=42, verbosity=-1, class_weight="balanced")
    model.fit(X_train, y_train, categorical_feature=CATEGORICAL_COLUMNS)

    probabilities = model.predict_proba(X_test)[:, 1]
    predictions = model.predict(X_test)
    metrics = {
        "auroc": float(roc_auc_score(y_test, probabilities)),
        "precision": float(precision_score(y_test, predictions, zero_division=0)),
        "recall": float(recall_score(y_test, predictions, zero_division=0)),
    }
    return model, metrics


def train_and_register_all_models(db: Session) -> list[uuid.UUID]:
    import hashlib
    import os
    import tempfile

    import joblib
    import shap

    from app.models.model_registry import ModelRegistry
    from app.services.model_storage import upload_model_artifact

    df = build_feature_dataframe(db)
    dataset_hash = hashlib.sha256(pd.util.hash_pandas_object(df, index=True).values.tobytes()).hexdigest()[:16]
    row_count = len(df)

    model_ids: list[uuid.UUID] = []

    los_model, los_metrics = train_los_model(df)
    los_explainer = shap.TreeExplainer(los_model)
    los_expected_value = los_explainer.expected_value
    if isinstance(los_expected_value, (list, tuple)):
        los_expected_value = los_expected_value[0]

    with tempfile.TemporaryDirectory() as tmp_dir:
        local_path = os.path.join(tmp_dir, "los_prediction_lightgbm_1.0.0.joblib")
        joblib.dump({"model": los_model, "feature_columns": FEATURE_COLUMNS, "categorical_columns": CATEGORICAL_COLUMNS}, local_path)
        object_key = "models/los_prediction_lightgbm_1.0.0.joblib"
        upload_model_artifact(local_path, object_key)

    los_entry = ModelRegistry(
        model_name="los_prediction_lightgbm",
        model_type="REGRESSION",
        algorithm="LightGBM",
        version="1.0.0",
        status="DEVELOPMENT",
        training_dataset_hash=dataset_hash,
        training_row_count=row_count,
        hyperparameters=los_model.get_params(),
        metrics=los_metrics,
        artifact_path=object_key,
        shap_baseline={"expected_value": float(los_expected_value)},
    )
    db.add(los_entry)
    db.flush()
    model_ids.append(los_entry.model_id)

    icu_model, icu_metrics = train_icu_transfer_model(df)
    icu_explainer = shap.TreeExplainer(icu_model)
    icu_expected_value = icu_explainer.expected_value
    if isinstance(icu_expected_value, (list, tuple)):
        icu_expected_value = icu_expected_value[1] if len(icu_expected_value) > 1 else icu_expected_value[0]

    with tempfile.TemporaryDirectory() as tmp_dir:
        local_path = os.path.join(tmp_dir, "icu_transfer_lightgbm_1.0.0.joblib")
        joblib.dump({"model": icu_model, "feature_columns": FEATURE_COLUMNS, "categorical_columns": CATEGORICAL_COLUMNS}, local_path)
        object_key = "models/icu_transfer_lightgbm_1.0.0.joblib"
        upload_model_artifact(local_path, object_key)

    icu_entry = ModelRegistry(
        model_name="icu_transfer_lightgbm",
        model_type="CLASSIFICATION",
        algorithm="LightGBM",
        version="1.0.0",
        status="DEVELOPMENT",
        training_dataset_hash=dataset_hash,
        training_row_count=row_count,
        hyperparameters=icu_model.get_params(),
        metrics=icu_metrics,
        artifact_path=object_key,
        shap_baseline={"expected_value": float(icu_expected_value)},
    )
    db.add(icu_entry)
    db.flush()
    model_ids.append(icu_entry.model_id)

    db.commit()
    return model_ids


if __name__ == "__main__":
    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        ids = train_and_register_all_models(session)
        print(f"Trained and registered {len(ids)} models: {ids}")
        print("Both models are in DEVELOPMENT status.")
        print("Promote each to production via: POST /api/v1/models/{model_id}/promote")
    finally:
        session.close()
```

- [ ] **Step 5: Fix the test's invalid `age` kwarg** — in the test file written in Step 2, remove the `age=None,` line from the first `Encounter(...)` call in `test_build_feature_dataframe_derives_is_icu_transfer_from_disposition` (Encounter has no `age` field — this was called out as a known issue to fix before running).

- [ ] **Step 6: Run tests to verify they pass**

```bash
uv run pytest tests/test_model_training.py -v
```

Expected: PASS — `3 passed`. (Note: `train_and_register_all_models` is NOT directly tested here since it requires real R2 credentials to complete — it's exercised manually in Step 7 below, and indirectly via the API route tests in Task 5, which mock/stub around the storage call.)

- [ ] **Step 7: Attempt a manual training run against the local dev database** (this will fail at the R2 upload step since credentials are placeholders — that's expected and correct per this task's design; verify the failure message is the clear one from Task 2, not a cryptic boto3 stack trace)

```bash
uv run python -m app.services.model_training
```

Expected: the script runs feature engineering and model training successfully, then fails with `RuntimeError: R2 credentials are not configured. Missing environment variable(s): R2_ENDPOINT_URL, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET_NAME. Set these in backend/.env...` — this confirms the pipeline works end-to-end up to the point where real credentials are genuinely required, which is the correct, honest failure mode per the Global Constraints. Do not treat this as a task failure; it's expected until the user provisions R2.

- [ ] **Step 8: Commit**

```bash
git add backend/pyproject.toml backend/uv.lock backend/app/services/model_training.py backend/tests/test_model_training.py
git commit -m "feat: add feature engineering and LightGBM training for LOS and ICU-transfer models"
```

---

## Task 4: SHAP Explanation Service

**Files:**
- Create: `backend/app/services/explanation_service.py`
- Create: `backend/tests/test_explanation_service.py`

**Interfaces:**
- Consumes: `app.services.model_storage.download_model_artifact` (Task 2), `app.models.model_registry.ModelRegistry` (Task 1)
- Produces: `load_model_bundle(artifact_path: str) -> dict` (downloads from R2 to a temp file, returns the joblib-loaded dict `{"model": ..., "feature_columns": [...], "categorical_columns": [...]}`); `explain_prediction(model_bundle: dict, input_row: dict, shap_baseline: float, is_classifier: bool = False) -> dict` (returns `{"top_features": [{"feature": str, "value": Any, "shap_value": float, "direction": "increases"|"decreases"}, ...]}` — top 5 by absolute SHAP value, no network/DB access needed, pure function given an already-loaded model).

- [ ] **Step 1: Add the `shap` dependency**

```bash
cd backend && export PATH="$HOME/.local/bin:$PATH" && uv add shap
```

Expected: `pyproject.toml` and `uv.lock` updated.

- [ ] **Step 2: Write the failing tests** (test `explain_prediction` directly — it's a pure function given a model, so no R2/network access needed for this test; `load_model_bundle` is tested separately for its credential-error behavior, matching Task 2's pattern)

`backend/tests/test_explanation_service.py`:
```python
import numpy as np
import pandas as pd
import pytest
import lightgbm as lgb

from app.services.explanation_service import explain_prediction, load_model_bundle


def _train_tiny_regressor():
    rng = np.random.default_rng(0)
    X = pd.DataFrame(
        {
            "age": rng.integers(1, 90, 100),
            "wait_triage_minutes": rng.integers(1, 120, 100),
        }
    )
    y = X["age"] * 0.1 + X["wait_triage_minutes"] * 0.05
    model = lgb.LGBMRegressor(random_state=42, verbosity=-1)
    model.fit(X, y)
    return model, X


def test_explain_prediction_returns_top_features_with_direction():
    model, X = _train_tiny_regressor()
    bundle = {"model": model, "feature_columns": ["age", "wait_triage_minutes"], "categorical_columns": []}
    input_row = {"age": 74, "wait_triage_minutes": 15}

    result = explain_prediction(bundle, input_row, shap_baseline=5.0, is_classifier=False)

    assert "top_features" in result
    assert len(result["top_features"]) <= 5
    for feature in result["top_features"]:
        assert feature["feature"] in ["age", "wait_triage_minutes"]
        assert feature["direction"] in ["increases", "decreases"]
        assert isinstance(feature["shap_value"], float)


def test_explain_prediction_sorts_by_absolute_shap_value():
    model, X = _train_tiny_regressor()
    bundle = {"model": model, "feature_columns": ["age", "wait_triage_minutes"], "categorical_columns": []}
    input_row = {"age": 85, "wait_triage_minutes": 5}

    result = explain_prediction(bundle, input_row, shap_baseline=5.0, is_classifier=False)

    abs_values = [abs(f["shap_value"]) for f in result["top_features"]]
    assert abs_values == sorted(abs_values, reverse=True)


def test_load_model_bundle_raises_clear_error_when_credentials_unset(monkeypatch):
    monkeypatch.setattr("app.core.config.settings.r2_endpoint_url", None)
    monkeypatch.setattr("app.core.config.settings.r2_access_key_id", None)
    monkeypatch.setattr("app.core.config.settings.r2_secret_access_key", None)
    monkeypatch.setattr("app.core.config.settings.r2_bucket_name", None)

    with pytest.raises(RuntimeError, match="R2 credentials are not configured"):
        load_model_bundle("models/los_prediction_lightgbm_1.0.0.joblib")
```

- [ ] **Step 3: Run tests to verify they fail**

```bash
uv run pytest tests/test_explanation_service.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.explanation_service'`.

- [ ] **Step 4: Write `app/services/explanation_service.py`**

```python
import os
import tempfile

import joblib
import pandas as pd
import shap

from app.services.model_storage import download_model_artifact


def load_model_bundle(artifact_path: str) -> dict:
    # joblib.load executes arbitrary code for untrusted pickle input. Safe here:
    # artifact_path always points at an object *we* wrote to our own R2 bucket
    # during training (model_training.py), never at user-supplied or third-party
    # data. Do not extend this function to load artifacts from any other source
    # without re-evaluating this trust boundary.
    with tempfile.TemporaryDirectory() as tmp_dir:
        local_path = os.path.join(tmp_dir, "model.joblib")
        download_model_artifact(artifact_path, local_path)
        return joblib.load(local_path)


def explain_prediction(
    model_bundle: dict,
    input_row: dict,
    shap_baseline: float,
    is_classifier: bool = False,
) -> dict:
    model = model_bundle["model"]
    feature_columns = model_bundle["feature_columns"]
    categorical_columns = model_bundle["categorical_columns"]

    df = pd.DataFrame([input_row])[feature_columns]
    for col in categorical_columns:
        df[col] = df[col].astype("category")

    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(df)

    if is_classifier and isinstance(shap_values, list):
        shap_values = shap_values[1]

    row_shap_values = shap_values[0]

    contributions = []
    for i, feature in enumerate(feature_columns):
        value = row_shap_values[i]
        contributions.append(
            {
                "feature": feature,
                "value": input_row.get(feature),
                "shap_value": float(value),
                "direction": "increases" if value > 0 else "decreases",
            }
        )

    contributions.sort(key=lambda c: abs(c["shap_value"]), reverse=True)
    return {"top_features": contributions[:5]}
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
uv run pytest tests/test_explanation_service.py -v
```

Expected: PASS — `3 passed`.

- [ ] **Step 6: Commit**

```bash
git add backend/pyproject.toml backend/uv.lock backend/app/services/explanation_service.py backend/tests/test_explanation_service.py
git commit -m "feat: add SHAP explanation service"
```

---

## Task 5: Prediction & Model Management API Routes

**Files:**
- Create: `backend/app/schemas/predictions.py`
- Create: `backend/app/schemas/model_registry.py`
- Create: `backend/app/api/v1/predictions.py`
- Create: `backend/app/api/v1/models.py`
- Modify: `backend/app/api/v1/router.py`
- Create: `backend/tests/test_prediction_routes.py`
- Create: `backend/tests/test_model_routes.py`

**Interfaces:**
- Consumes: `app.services.explanation_service.load_model_bundle`, `explain_prediction` (Task 4), `app.models.model_registry.ModelRegistry` (Task 1), `app.api.deps.get_current_user`, `require_role` (existing), `app.models.user.UserRole` (existing)
- Produces: `POST /api/v1/predictions/los`, `POST /api/v1/predictions/icu-transfer`, `GET /api/v1/models`, `POST /api/v1/models/{model_id}/promote` — all requiring a valid Bearer token; the promote route additionally requiring `operations_manager` or `system_admin` role (403 otherwise).

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_prediction_routes.py`:
```python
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


def test_predict_los_returns_404_when_no_production_model(client, auth_headers):
    payload = {
        "age": 40, "gender": "male", "patient_type": None, "arrival_mode": "walk-in",
        "triage_category": "non-urgent", "wait_triage_minutes": 5, "wait_doctor_minutes": 20,
        "source_dataset": "ed_overcrowding",
    }
    response = client.post("/api/v1/predictions/los", json=payload, headers=auth_headers)
    assert response.status_code == 404
```

`backend/tests/test_model_routes.py`:
```python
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
        email=f"{role.value}@hospital.org",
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_prediction_routes.py tests/test_model_routes.py -v
```

Expected: FAIL — `404 Not Found` for all new routes.

- [ ] **Step 3: Write `app/schemas/predictions.py`**

```python
from pydantic import BaseModel


class PredictionInput(BaseModel):
    age: int | None = None
    gender: str | None = None
    patient_type: str | None = None
    arrival_mode: str | None = None
    triage_category: str | None = None
    wait_triage_minutes: int | None = None
    wait_doctor_minutes: int | None = None
    source_dataset: str


class FeatureContribution(BaseModel):
    feature: str
    value: str | int | float | None
    shap_value: float
    direction: str


class Explanation(BaseModel):
    top_features: list[FeatureContribution]


class LOSPredictionValue(BaseModel):
    value_hours: float
    model_version: str


class LOSPredictionResponse(BaseModel):
    prediction: LOSPredictionValue
    explanation: Explanation


class ICUTransferPredictionValue(BaseModel):
    probability: float
    predicted_class: bool
    model_version: str


class ICUTransferPredictionResponse(BaseModel):
    prediction: ICUTransferPredictionValue
    explanation: Explanation
```

- [ ] **Step 4: Write `app/schemas/model_registry.py`**

```python
import uuid
from datetime import datetime

from pydantic import BaseModel


class ModelRegistryEntry(BaseModel):
    model_id: uuid.UUID
    model_name: str
    model_type: str
    algorithm: str
    version: str
    status: str
    metrics: dict | None
    created_at: datetime
    promoted_at: datetime | None
```

- [ ] **Step 5: Write `app/api/v1/predictions.py`**

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.model_registry import ModelRegistry
from app.models.user import User
from app.schemas.predictions import (
    Explanation,
    ICUTransferPredictionResponse,
    ICUTransferPredictionValue,
    LOSPredictionResponse,
    LOSPredictionValue,
    PredictionInput,
)
from app.services.explanation_service import explain_prediction, load_model_bundle

router = APIRouter(prefix="/predictions", tags=["predictions"])


def _get_production_model(db: Session, model_name: str) -> ModelRegistry:
    entry = (
        db.query(ModelRegistry)
        .filter(ModelRegistry.model_name == model_name, ModelRegistry.status == "PRODUCTION")
        .first()
    )
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No production model found for '{model_name}'. Train and promote a model first.",
        )
    return entry


@router.post("/los", response_model=LOSPredictionResponse)
def predict_los(
    payload: PredictionInput,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LOSPredictionResponse:
    entry = _get_production_model(db, "los_prediction_lightgbm")
    bundle = load_model_bundle(entry.artifact_path)

    input_row = payload.model_dump()
    df_row = {col: input_row.get(col) for col in bundle["feature_columns"]}
    import pandas as pd

    df = pd.DataFrame([df_row])[bundle["feature_columns"]]
    for col in bundle["categorical_columns"]:
        df[col] = df[col].astype("category")

    predicted_value = float(bundle["model"].predict(df)[0])

    explanation_dict = explain_prediction(
        bundle, df_row, entry.shap_baseline["expected_value"], is_classifier=False
    )

    return LOSPredictionResponse(
        prediction=LOSPredictionValue(value_hours=predicted_value, model_version=entry.version),
        explanation=Explanation(**explanation_dict),
    )


@router.post("/icu-transfer", response_model=ICUTransferPredictionResponse)
def predict_icu_transfer(
    payload: PredictionInput,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ICUTransferPredictionResponse:
    entry = _get_production_model(db, "icu_transfer_lightgbm")
    bundle = load_model_bundle(entry.artifact_path)

    input_row = payload.model_dump()
    df_row = {col: input_row.get(col) for col in bundle["feature_columns"]}
    import pandas as pd

    df = pd.DataFrame([df_row])[bundle["feature_columns"]]
    for col in bundle["categorical_columns"]:
        df[col] = df[col].astype("category")

    probability = float(bundle["model"].predict_proba(df)[0][1])

    explanation_dict = explain_prediction(
        bundle, df_row, entry.shap_baseline["expected_value"], is_classifier=True
    )

    return ICUTransferPredictionResponse(
        prediction=ICUTransferPredictionValue(
            probability=probability,
            predicted_class=probability >= 0.5,
            model_version=entry.version,
        ),
        explanation=Explanation(**explanation_dict),
    )
```

- [ ] **Step 6: Write `app/api/v1/models.py`**

```python
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_role
from app.db.session import get_db
from app.models.model_registry import ModelRegistry
from app.models.user import User, UserRole
from app.schemas.model_registry import ModelRegistryEntry

router = APIRouter(prefix="/models", tags=["models"])


@router.get("", response_model=list[ModelRegistryEntry])
def list_models(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ModelRegistryEntry]:
    entries = db.query(ModelRegistry).order_by(ModelRegistry.created_at.desc()).all()
    return [ModelRegistryEntry.model_validate(entry, from_attributes=True) for entry in entries]


@router.post("/{model_id}/promote", response_model=ModelRegistryEntry)
def promote_model(
    model_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.OPERATIONS_MANAGER, UserRole.SYSTEM_ADMIN)),
) -> ModelRegistryEntry:
    entry = db.query(ModelRegistry).filter(ModelRegistry.model_id == model_id).first()
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Model not found")

    previous_production = (
        db.query(ModelRegistry)
        .filter(ModelRegistry.model_name == entry.model_name, ModelRegistry.status == "PRODUCTION")
        .first()
    )
    if previous_production is not None:
        previous_production.status = "DEPRECATED"

    entry.status = "PRODUCTION"
    entry.promoted_at = datetime.now(timezone.utc)
    entry.promoted_by = current_user.user_id

    db.commit()
    db.refresh(entry)
    return ModelRegistryEntry.model_validate(entry, from_attributes=True)
```

- [ ] **Step 7: Modify `app/api/v1/router.py`** to mount both new routers

```python
from fastapi import APIRouter

from app.api.v1 import auth, dashboard, models, patient_flow, predictions

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(patient_flow.router)
api_router.include_router(predictions.router)
api_router.include_router(models.router)
```

- [ ] **Step 8: Run tests to verify they pass**

```bash
uv run pytest tests/test_prediction_routes.py tests/test_model_routes.py -v
```

Expected: PASS — `3 passed` and `4 passed`.

- [ ] **Step 9: Run the full backend test suite to check for regressions**

```bash
uv run pytest -v
```

Expected: all tests pass, no regressions.

- [ ] **Step 10: Commit**

```bash
git add backend/app/schemas/predictions.py backend/app/schemas/model_registry.py
git add backend/app/api/v1/predictions.py backend/app/api/v1/models.py backend/app/api/v1/router.py
git add backend/tests/test_prediction_routes.py backend/tests/test_model_routes.py
git commit -m "feat: add prediction and model management API routes"
```

---

## Task 6: Frontend Prediction API Client

**Files:**
- Create: `frontend/src/lib/predictions-api.ts`

**Interfaces:**
- Consumes: nothing new from earlier frontend tasks (this is the first Phase 3 frontend file); mirrors the pattern in the existing `frontend/src/lib/analytics-api.ts`
- Produces: TypeScript types `PredictionInput`, `FeatureContribution`, `Explanation`, `LOSPredictionResponse`, `ICUTransferPredictionResponse` (mirroring Task 5's Pydantic schemas field-for-field); `submitLOSPrediction(input: PredictionInput): Promise<LOSPredictionResponse>` and `submitICUTransferPrediction(input: PredictionInput): Promise<ICUTransferPredictionResponse>` — these are CLIENT-side submission functions (unlike `analytics-api.ts`'s server-side `authorizedFetch` pattern), since the prediction forms are interactive Client Components that submit user input; they call a same-origin Next.js proxy route (added in Task 7) rather than the backend directly, for the same httpOnly-cookie reason established in Phase 2's `/api/patient-flow/cohorts` proxy.

- [ ] **Step 1: Write `frontend/src/lib/predictions-api.ts`**

```typescript
export interface PredictionInput {
  age: number | null;
  gender: string | null;
  patient_type: string | null;
  arrival_mode: string | null;
  triage_category: string | null;
  wait_triage_minutes: number | null;
  wait_doctor_minutes: number | null;
  source_dataset: string;
}

export interface FeatureContribution {
  feature: string;
  value: string | number | null;
  shap_value: number;
  direction: "increases" | "decreases";
}

export interface Explanation {
  top_features: FeatureContribution[];
}

export interface LOSPredictionResponse {
  prediction: { value_hours: number; model_version: string };
  explanation: Explanation;
}

export interface ICUTransferPredictionResponse {
  prediction: { probability: number; predicted_class: boolean; model_version: string };
  explanation: Explanation;
}

async function submitPrediction<T>(path: string, input: PredictionInput): Promise<T> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Prediction failed" }));
    throw new Error(body.detail ?? "Prediction failed");
  }

  return response.json();
}

export const submitLOSPrediction = (input: PredictionInput) =>
  submitPrediction<LOSPredictionResponse>("/api/predictions/los", input);

export const submitICUTransferPrediction = (input: PredictionInput) =>
  submitPrediction<ICUTransferPredictionResponse>("/api/predictions/icu-transfer", input);
```

- [ ] **Step 2: Verify TypeScript compiles cleanly**

```bash
cd frontend && pnpm exec tsc --noEmit
```

Expected: no errors (this file isn't imported anywhere yet, so it just needs to be syntactically and structurally valid on its own).

- [ ] **Step 3: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add frontend/src/lib/predictions-api.ts
git commit -m "feat: add frontend prediction API client"
```

---

## Task 7: Length of Stay Prediction Page

**Files:**
- Create: `frontend/src/app/api/predictions/los/route.ts`
- Create: `frontend/src/app/predictions/length-of-stay/page.tsx`
- Create: `frontend/src/components/predictions/prediction-form.tsx`
- Create: `frontend/src/components/predictions/shap-breakdown-chart.tsx`
- Modify: `frontend/src/app/dashboard/page.tsx`

**Interfaces:**
- Consumes: `submitLOSPrediction`, `PredictionInput`, `LOSPredictionResponse` (Task 6)
- Produces: the rendered `/predictions/length-of-stay` page; `PredictionForm` component (props: `sourceDatasetOptions: string[]`, `onSubmit: (input: PredictionInput) => Promise<void>`, `isSubmitting: boolean`) — reusable by Task 8's ICU-transfer page; `ShapBreakdownChart` component (props: `data: FeatureContribution[]`) — also reusable by Task 8.

- [ ] **Step 1: Write the server-side proxy Route Handler** `frontend/src/app/api/predictions/los/route.ts` (mirrors the existing `/api/patient-flow/cohorts/route.ts` pattern — reads the httpOnly cookie server-side, forwards as Bearer header, since the prediction form below is a Client Component)

```typescript
import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function POST(request: NextRequest) {
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;

  if (!accessToken) {
    return NextResponse.json({ detail: "Not authenticated" }, { status: 401 });
  }

  const body = await request.json();

  const backendResponse = await fetch(`${API_BASE_URL}/api/v1/predictions/los`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(body),
  });

  const responseBody = await backendResponse.json();
  return NextResponse.json(responseBody, { status: backendResponse.status });
}
```

- [ ] **Step 2: Write `frontend/src/components/predictions/shap-breakdown-chart.tsx`**

```tsx
"use client";

import ReactECharts from "echarts-for-react";

import type { FeatureContribution } from "@/lib/predictions-api";

export function ShapBreakdownChart({ data }: { data: FeatureContribution[] }) {
  const sorted = [...data].reverse();

  const option = {
    xAxis: { type: "value", name: "SHAP value (impact on prediction)" },
    yAxis: {
      type: "category",
      data: sorted.map((f) => `${f.feature} = ${f.value ?? "unset"}`),
    },
    series: [
      {
        type: "bar",
        data: sorted.map((f) => ({
          value: f.shap_value,
          itemStyle: { color: f.direction === "increases" ? "#d9480f" : "#2f9e44" },
        })),
      },
    ],
    tooltip: { trigger: "axis" },
    grid: { left: 160 },
  };

  return <ReactECharts option={option} style={{ height: 280 }} />;
}
```

- [ ] **Step 3: Write `frontend/src/components/predictions/prediction-form.tsx`**

```tsx
"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { PredictionInput } from "@/lib/predictions-api";

interface PredictionFormProps {
  onSubmit: (input: PredictionInput) => Promise<void>;
  isSubmitting: boolean;
}

const SOURCE_DATASET_OPTIONS = ["ed_overcrowding", "triage_systems"];

export function PredictionForm({ onSubmit, isSubmitting }: PredictionFormProps) {
  const [age, setAge] = useState("");
  const [gender, setGender] = useState("");
  const [patientType, setPatientType] = useState("");
  const [arrivalMode, setArrivalMode] = useState("");
  const [triageCategory, setTriageCategory] = useState("");
  const [waitTriageMinutes, setWaitTriageMinutes] = useState("");
  const [waitDoctorMinutes, setWaitDoctorMinutes] = useState("");
  const [sourceDataset, setSourceDataset] = useState(SOURCE_DATASET_OPTIONS[0]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    await onSubmit({
      age: age ? Number(age) : null,
      gender: gender || null,
      patient_type: patientType || null,
      arrival_mode: arrivalMode || null,
      triage_category: triageCategory || null,
      wait_triage_minutes: waitTriageMinutes ? Number(waitTriageMinutes) : null,
      wait_doctor_minutes: waitDoctorMinutes ? Number(waitDoctorMinutes) : null,
      source_dataset: sourceDataset,
    });
  }

  return (
    <form onSubmit={handleSubmit} className="grid grid-cols-2 gap-4 max-w-xl">
      <div className="flex flex-col gap-1">
        <Label htmlFor="age">Age</Label>
        <Input id="age" type="number" value={age} onChange={(e) => setAge(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="gender">Gender</Label>
        <Input id="gender" value={gender} onChange={(e) => setGender(e.target.value)} placeholder="male / female" />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="patient-type">Patient Type</Label>
        <Input id="patient-type" value={patientType} onChange={(e) => setPatientType(e.target.value)} placeholder="pediatric / trauma / ..." />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="arrival-mode">Arrival Mode</Label>
        <Input id="arrival-mode" value={arrivalMode} onChange={(e) => setArrivalMode(e.target.value)} placeholder="ambulance / walk-in / ..." />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="triage-category">Triage Category</Label>
        <Input id="triage-category" value={triageCategory} onChange={(e) => setTriageCategory(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="source-dataset">Source Dataset</Label>
        <select
          id="source-dataset"
          value={sourceDataset}
          onChange={(e) => setSourceDataset(e.target.value)}
          className="h-9 rounded-md border border-input bg-transparent px-3 text-sm"
        >
          {SOURCE_DATASET_OPTIONS.map((option) => (
            <option key={option} value={option}>{option}</option>
          ))}
        </select>
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="wait-triage">Wait Triage (minutes)</Label>
        <Input id="wait-triage" type="number" value={waitTriageMinutes} onChange={(e) => setWaitTriageMinutes(e.target.value)} />
      </div>
      <div className="flex flex-col gap-1">
        <Label htmlFor="wait-doctor">Wait Doctor (minutes)</Label>
        <Input id="wait-doctor" type="number" value={waitDoctorMinutes} onChange={(e) => setWaitDoctorMinutes(e.target.value)} />
      </div>
      <div className="col-span-2">
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Predicting..." : "Predict"}
        </Button>
      </div>
    </form>
  );
}
```

- [ ] **Step 4: Write `frontend/src/app/predictions/length-of-stay/page.tsx`**

```tsx
"use client";

import { useState } from "react";
import { redirect } from "next/navigation";

import { PredictionForm } from "@/components/predictions/prediction-form";
import { ShapBreakdownChart } from "@/components/predictions/shap-breakdown-chart";
import { submitLOSPrediction, type LOSPredictionResponse, type PredictionInput } from "@/lib/predictions-api";

export default function LengthOfStayPredictionPage() {
  const [result, setResult] = useState<LOSPredictionResponse | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(input: PredictionInput) {
    setIsSubmitting(true);
    setError(null);
    try {
      const response = await submitLOSPrediction(input);
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Prediction failed");
      setResult(null);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold">Length of Stay Prediction</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        Predicts expected length of stay in hours from intake features, using a LightGBM model
        trained on real emergency department encounters.
      </p>

      <div className="mt-6">
        <PredictionForm onSubmit={handleSubmit} isSubmitting={isSubmitting} />
      </div>

      {error && <p className="mt-4 text-sm text-destructive">{error}</p>}

      {result && (
        <div className="mt-6 max-w-xl">
          <div className="rounded-md border p-4">
            <p className="text-lg font-semibold">
              Predicted stay: {result.prediction.value_hours.toFixed(1)} hours
            </p>
            <p className="text-xs text-muted-foreground">Model version {result.prediction.model_version}</p>
          </div>
          <h2 className="mt-4 mb-2 text-lg font-semibold">Why this prediction?</h2>
          <ShapBreakdownChart data={result.explanation.top_features} />
        </div>
      )}
    </div>
  );
}
```

Note: this page has no server-side `getCurrentUser()` auth guard because it's a Client Component (`"use client"` — required since it holds interactive form state) — auth is enforced by the existing `frontend/src/middleware.ts` (Phase 1), which already redirects any request without an `access_token` cookie to `/login` before this page ever renders, and by the proxy route's own 401 check. This matches how `frontend/src/components/patient-flow/cohort-filter.tsx` (a Client Component) relies on the same middleware + proxy pattern rather than duplicating a server-side check in a client page.

- [ ] **Step 5: Add a navigation link** — modify `frontend/src/app/dashboard/page.tsx`: find the existing header area where the "Patient Flow Analytics" link (added in Phase 2's final fix wave) sits, and add a second `<Link href="/predictions/length-of-stay">` right next to it with visible text "LOS Prediction", using the same Tailwind classes as the existing link for visual consistency.

- [ ] **Step 6: Verify TypeScript compiles and the app builds**

```bash
cd frontend
pnpm exec tsc --noEmit
pnpm build
```

Expected: both succeed with no errors.

- [ ] **Step 7: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add frontend/src/app/api/predictions/los frontend/src/app/predictions/length-of-stay
git add frontend/src/components/predictions frontend/src/app/dashboard/page.tsx
git commit -m "feat: build Length of Stay prediction page with SHAP breakdown"
```

---

## Task 8: ICU Transfer Prediction Page

**Files:**
- Create: `frontend/src/app/api/predictions/icu-transfer/route.ts`
- Create: `frontend/src/app/predictions/icu-transfer/page.tsx`
- Modify: `frontend/src/app/dashboard/page.tsx`

**Interfaces:**
- Consumes: `submitICUTransferPrediction`, `ICUTransferPredictionResponse` (Task 6), `PredictionForm`, `ShapBreakdownChart` (Task 7 — both are shared, reusable components)
- Produces: the rendered `/predictions/icu-transfer` page.

- [ ] **Step 1: Write the server-side proxy Route Handler** `frontend/src/app/api/predictions/icu-transfer/route.ts` (identical structure to Task 7's `los/route.ts`, just pointing at the backend's `/api/v1/predictions/icu-transfer` endpoint)

```typescript
import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function POST(request: NextRequest) {
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;

  if (!accessToken) {
    return NextResponse.json({ detail: "Not authenticated" }, { status: 401 });
  }

  const body = await request.json();

  const backendResponse = await fetch(`${API_BASE_URL}/api/v1/predictions/icu-transfer`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(body),
  });

  const responseBody = await backendResponse.json();
  return NextResponse.json(responseBody, { status: backendResponse.status });
}
```

- [ ] **Step 2: Write `frontend/src/app/predictions/icu-transfer/page.tsx`**

```tsx
"use client";

import { useState } from "react";

import { PredictionForm } from "@/components/predictions/prediction-form";
import { ShapBreakdownChart } from "@/components/predictions/shap-breakdown-chart";
import { submitICUTransferPrediction, type ICUTransferPredictionResponse, type PredictionInput } from "@/lib/predictions-api";

export default function ICUTransferPredictionPage() {
  const [result, setResult] = useState<ICUTransferPredictionResponse | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(input: PredictionInput) {
    setIsSubmitting(true);
    setError(null);
    try {
      const response = await submitICUTransferPrediction(input);
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Prediction failed");
      setResult(null);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold">ICU Transfer Prediction</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        Predicts the probability that a patient&apos;s disposition will be ICU, based on intake
        features. This is a reframing of the original unplanned-transfer design (which would need
        vitals-trajectory data we don&apos;t have) into an intake-time outcome prediction — see the
        Phase 3 design doc for details.
      </p>

      <div className="mt-6">
        <PredictionForm onSubmit={handleSubmit} isSubmitting={isSubmitting} />
      </div>

      {error && <p className="mt-4 text-sm text-destructive">{error}</p>}

      {result && (
        <div className="mt-6 max-w-xl">
          <div className="rounded-md border p-4">
            <p className="text-lg font-semibold">
              ICU probability: {(result.prediction.probability * 100).toFixed(1)}%
            </p>
            <p className="text-sm text-muted-foreground">
              Predicted outcome: {result.prediction.predicted_class ? "ICU" : "Not ICU"}
            </p>
            <p className="text-xs text-muted-foreground">Model version {result.prediction.model_version}</p>
          </div>
          <h2 className="mt-4 mb-2 text-lg font-semibold">Why this prediction?</h2>
          <ShapBreakdownChart data={result.explanation.top_features} />
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 3: Add a navigation link** — modify `frontend/src/app/dashboard/page.tsx` again: add a third `<Link href="/predictions/icu-transfer">` next to the "LOS Prediction" link from Task 7, with visible text "ICU Transfer Prediction", same styling.

- [ ] **Step 4: Verify TypeScript compiles and the app builds**

```bash
cd frontend
pnpm exec tsc --noEmit
pnpm build
```

Expected: both succeed with no errors.

- [ ] **Step 5: Manual end-to-end verification** — since real predictions require a PRODUCTION model in the registry, which requires real R2 credentials to have completed training (per this plan's Task 3, Step 7 — expected to fail at the R2 step until the user provisions credentials), this verification checks that the pages render correctly and handle the "no production model" case gracefully, not that a real prediction succeeds:

```bash
cd /Users/main/Documents/PulseIQ/backend && export PATH="$HOME/.local/bin:$PATH" && uv run uvicorn app.main:app --reload --port 8000 &
cd /Users/main/Documents/PulseIQ/frontend && pnpm dev &
sleep 3
curl -s -c /tmp/pulseiq_cookies.txt -X POST http://localhost:3000/api/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@pulseiq.dev", "password": "changeme123"}'
curl -s -b /tmp/pulseiq_cookies.txt http://localhost:3000/predictions/length-of-stay | grep -o "Length of Stay Prediction"
curl -s -b /tmp/pulseiq_cookies.txt http://localhost:3000/predictions/icu-transfer | grep -o "ICU Transfer Prediction"
```

Expected: both page titles print, confirming both pages render correctly behind auth. Stop background processes afterward (`pkill -f uvicorn`, `pkill -f "next dev"`).

- [ ] **Step 6: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add frontend/src/app/api/predictions/icu-transfer frontend/src/app/predictions/icu-transfer frontend/src/app/dashboard/page.tsx
git commit -m "feat: build ICU transfer prediction page"
```

---

## Self-Review Notes

**Spec coverage:** Every section of the design doc maps to a task — model registry schema (Task 1), R2 artifact storage with clear-failure-on-missing-credentials (Task 2), feature engineering and both LightGBM models (Task 3), SHAP explanation service (Task 4), prediction + model management API routes including the promote workflow and RBAC (Task 5), frontend API client (Task 6), and both prediction pages with SHAP visualization and navigation (Tasks 7-8). The confirmed real `disposition='icu'` value (verified against live data before writing this plan: 646 rows, 408+238 split across both sources) is used directly rather than left as an assumption. The explicit FR-3.4b reframing is documented in the ICU-transfer page's own UI copy, not just the design doc, continuing the pattern Phase 2 established of surfacing honest limitations to the end user, not just in internal docs.

**Placeholder scan:** No TBD/TODO markers. Every step has complete, runnable code or exact commands. The one genuinely-expected "failure" (Task 3 Step 7's R2 credential error) is explicitly called out as correct, honest behavior per the Global Constraints, not a gap to fill later.

**Type consistency:** `PredictionInput`/`FeatureContribution`/`Explanation`/`LOSPredictionResponse`/`ICUTransferPredictionResponse` are defined once in Task 5 (backend Pydantic) and mirrored exactly in Task 6 (frontend TypeScript), consumed identically by Tasks 7-8. `FEATURE_COLUMNS`/`CATEGORICAL_COLUMNS` defined in Task 3 are the single source of truth for what a "feature row" looks like, referenced by name (not redefined) in Task 4's `explain_prediction` and Task 5's prediction routes via the joblib-serialized bundle. `ModelRegistry`'s column names introduced in Task 1 are used identically by every subsequent task's queries — no renaming drift.
