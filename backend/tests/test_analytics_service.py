import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from testcontainers.postgres import PostgresContainer

from app.db.base import Base
from app.models.encounter import Encounter
from app.services.analytics_service import (
    get_dashboard_kpis,
    get_patient_type_radar,
    get_time_pattern_chart,
    get_wait_time_distribution,
)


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
    session.commit()
    session.close()


def _make_encounter(**overrides):
    defaults = {
        "source_dataset": "ed_overcrowding",
        "triage_category": "urgent",
        "wait_triage_minutes": 10,
        "wait_doctor_minutes": 30,
        "length_of_stay_hours": 3.0,
        "boarding_hours": 1.0,
        "left_without_being_seen": False,
        "doctor_patient_ratio": 0.2,
        "nurse_patient_ratio": 0.5,
    }
    defaults.update(overrides)
    return Encounter(**defaults)


def test_get_dashboard_kpis_computes_averages(db_session):
    db_session.add_all([
        _make_encounter(wait_triage_minutes=10, wait_doctor_minutes=20, length_of_stay_hours=2.0),
        _make_encounter(wait_triage_minutes=20, wait_doctor_minutes=40, length_of_stay_hours=4.0),
    ])
    db_session.commit()

    kpis = get_dashboard_kpis(db_session)

    assert kpis["avg_wait_triage_minutes"] == 15.0
    assert kpis["avg_wait_doctor_minutes"] == 30.0
    assert kpis["avg_length_of_stay_hours"] == 3.0


def test_get_dashboard_kpis_computes_lwbs_rate(db_session):
    db_session.add_all([
        _make_encounter(left_without_being_seen=True),
        _make_encounter(left_without_being_seen=False),
        _make_encounter(left_without_being_seen=False),
        _make_encounter(left_without_being_seen=False),
    ])
    db_session.commit()

    kpis = get_dashboard_kpis(db_session)

    assert kpis["lwbs_rate"] == pytest.approx(0.25)


def test_get_dashboard_kpis_returns_none_for_empty_metrics(db_session):
    db_session.add(
        Encounter(source_dataset="triage_systems", patient_type="pediatric", wait_triage_minutes=5)
    )
    db_session.commit()

    kpis = get_dashboard_kpis(db_session)

    assert kpis["avg_boarding_hours"] is None
    assert kpis["avg_doctor_patient_ratio"] is None


def test_get_dashboard_kpis_groups_by_patient_type(db_session):
    db_session.add_all([
        Encounter(source_dataset="triage_systems", patient_type="pediatric"),
        Encounter(source_dataset="triage_systems", patient_type="pediatric"),
        Encounter(source_dataset="triage_systems", patient_type="trauma"),
    ])
    db_session.commit()

    kpis = get_dashboard_kpis(db_session)

    assert kpis["encounters_by_patient_type"] == {"pediatric": 2, "trauma": 1}


def test_get_time_pattern_chart_groups_by_triage_category(db_session):
    db_session.add_all([
        _make_encounter(triage_category="urgent"),
        _make_encounter(triage_category="urgent"),
        _make_encounter(triage_category="non-urgent"),
    ])
    db_session.commit()

    result = get_time_pattern_chart(db_session)
    result_dict = {row["triage_category"]: row["count"] for row in result}

    assert result_dict["urgent"] == 2
    assert result_dict["non-urgent"] == 1


def test_get_patient_type_radar_computes_per_type_averages(db_session):
    db_session.add_all([
        Encounter(source_dataset="triage_systems", patient_type="pediatric", wait_triage_minutes=10, length_of_stay_hours=2.0),
        Encounter(source_dataset="triage_systems", patient_type="pediatric", wait_triage_minutes=20, length_of_stay_hours=4.0),
    ])
    db_session.commit()

    result = get_patient_type_radar(db_session)

    pediatric_row = next(row for row in result if row["patient_type"] == "pediatric")
    assert pediatric_row["avg_wait_minutes"] == 15.0
    assert pediatric_row["avg_los_hours"] == 3.0


def test_get_wait_time_distribution_buckets_by_10_minutes(db_session):
    db_session.add_all([
        _make_encounter(triage_category="urgent", wait_triage_minutes=5),
        _make_encounter(triage_category="urgent", wait_triage_minutes=12),
        _make_encounter(triage_category="urgent", wait_triage_minutes=25),
    ])
    db_session.commit()

    result = get_wait_time_distribution(db_session)

    buckets = {(row["bucket_min"], row["bucket_max"]): row["count"] for row in result if row["triage_category"] == "urgent"}
    assert buckets[(0, 10)] == 1
    assert buckets[(10, 20)] == 1
    assert buckets[(20, 30)] == 1
