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
