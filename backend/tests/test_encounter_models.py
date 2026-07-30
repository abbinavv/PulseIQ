import uuid

from app.models.encounter import Encounter
from app.models.patient import Patient


def test_patient_has_expected_columns():
    patient = Patient(age=34, gender="female")
    assert patient.age == 34
    assert patient.gender == "female"


def test_encounter_has_expected_columns():
    encounter = Encounter(
        patient_id=uuid.uuid4(),
        source_dataset="ed_overcrowding",
        triage_category="urgent",
        wait_triage_minutes=12,
        wait_doctor_minutes=45,
        length_of_stay_hours=3.5,
        boarding_hours=1.2,
        left_without_being_seen=False,
        doctor_patient_ratio=0.25,
        nurse_patient_ratio=0.5,
        satisfaction_rating="satisfied",
        disposition="discharged",
        year=2024,
    )
    assert encounter.source_dataset == "ed_overcrowding"
    assert encounter.wait_triage_minutes == 12
    assert encounter.length_of_stay_hours == 3.5


def test_encounter_supports_triage_systems_fields():
    encounter = Encounter(
        source_dataset="triage_systems",
        patient_type="pediatric",
        triage_category="emergent",
        wait_triage_minutes=8,
        wait_doctor_minutes=20,
        length_of_stay_hours=2.1,
        disposition="admitted",
        year=2023,
    )
    assert encounter.patient_type == "pediatric"
    assert encounter.source_dataset == "triage_systems"
