import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from testcontainers.postgres import PostgresContainer

from app.db.base import Base
from app.models.encounter import Encounter
from app.services.patient_flow_service import get_bottlenecks, get_cohort, get_sankey_flow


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


def test_get_sankey_flow_counts_by_path(db_session):
    db_session.add_all([
        Encounter(source_dataset="ed_overcrowding", arrival_mode="ambulance", triage_category="urgent", disposition="admitted"),
        Encounter(source_dataset="ed_overcrowding", arrival_mode="ambulance", triage_category="urgent", disposition="admitted"),
        Encounter(source_dataset="ed_overcrowding", arrival_mode="walk-in", triage_category="non-urgent", disposition="discharged"),
    ])
    db_session.commit()

    result = get_sankey_flow(db_session)
    result_map = {(r["arrival_mode"], r["triage_category"], r["disposition"]): r["count"] for r in result}

    assert result_map[("ambulance", "urgent", "admitted")] == 2
    assert result_map[("walk-in", "non-urgent", "discharged")] == 1


def test_get_bottlenecks_flags_cohort_above_1_5x_median(db_session):
    db_session.add_all([
        Encounter(source_dataset="triage_systems", patient_type="surgical", length_of_stay_hours=10.0),
        Encounter(source_dataset="triage_systems", patient_type="surgical", length_of_stay_hours=10.0),
        Encounter(source_dataset="triage_systems", patient_type="pediatric", length_of_stay_hours=2.0),
        Encounter(source_dataset="triage_systems", patient_type="pediatric", length_of_stay_hours=2.0),
    ])
    db_session.commit()

    result = get_bottlenecks(db_session)
    surgical_flag = next((r for r in result if r["patient_type"] == "surgical"), None)

    assert surgical_flag is not None
    assert surgical_flag["ratio"] > 1.5


def test_get_bottlenecks_excludes_cohort_below_threshold(db_session):
    db_session.add_all([
        Encounter(source_dataset="triage_systems", patient_type="medical", length_of_stay_hours=3.0),
        Encounter(source_dataset="triage_systems", patient_type="medical", length_of_stay_hours=3.1),
    ])
    db_session.commit()

    result = get_bottlenecks(db_session)
    medical_flag = next((r for r in result if r["patient_type"] == "medical"), None)

    assert medical_flag is None


def test_get_cohort_filters_by_patient_type(db_session):
    db_session.add_all([
        Encounter(source_dataset="triage_systems", patient_type="pediatric", wait_triage_minutes=10, length_of_stay_hours=2.0),
        Encounter(source_dataset="triage_systems", patient_type="trauma", wait_triage_minutes=30, length_of_stay_hours=5.0),
    ])
    db_session.commit()

    result = get_cohort(db_session, patient_type="pediatric")

    assert result["filtered_count"] == 1
    assert result["avg_wait_minutes"] == 10.0
    assert result["avg_los_hours"] == 2.0


def test_get_cohort_with_no_filters_returns_all(db_session):
    db_session.add_all([
        Encounter(source_dataset="triage_systems", patient_type="pediatric"),
        Encounter(source_dataset="triage_systems", patient_type="trauma"),
    ])
    db_session.commit()

    result = get_cohort(db_session)

    assert result["filtered_count"] == 2
