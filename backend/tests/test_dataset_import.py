from app.services.dataset_import import map_ed_overcrowding_row, map_triage_systems_row


def test_map_ed_overcrowding_row_produces_expected_fields():
    row = {
        "age": 45,
        "sex": "male",
        "arrival_mode": "ambulance",
        "triage_category": "urgent",
        "wait_triage_min": 15,
        "wait_doctor_min": 60,
        "ed_los_hrs": 4.2,
        "boarding_hrs": 2.0,
        "left_without_being_seen": 0,
        "doctor_patient_ratio": 0.3,
        "nurse_patient_ratio": 0.6,
        "patient_satisfaction": "satisfied",
        "disposition": "admitted",
        "year": 2024,
    }
    patient_fields, encounter_fields = map_ed_overcrowding_row(row)

    assert patient_fields == {"age": 45, "gender": "male"}
    assert encounter_fields["source_dataset"] == "ed_overcrowding"
    assert encounter_fields["arrival_mode"] == "ambulance"
    assert encounter_fields["triage_category"] == "urgent"
    assert encounter_fields["wait_triage_minutes"] == 15
    assert encounter_fields["wait_doctor_minutes"] == 60
    assert encounter_fields["length_of_stay_hours"] == 4.2
    assert encounter_fields["boarding_hours"] == 2.0
    assert encounter_fields["left_without_being_seen"] is False
    assert encounter_fields["doctor_patient_ratio"] == 0.3
    assert encounter_fields["nurse_patient_ratio"] == 0.6
    assert encounter_fields["satisfaction_rating"] == "satisfied"
    assert encounter_fields["disposition"] == "admitted"
    assert encounter_fields["year"] == 2024
    assert encounter_fields["patient_type"] is None


def test_map_ed_overcrowding_row_handles_missing_optional_fields():
    row = {
        "age": 30,
        "sex": "female",
        "arrival_mode": "walk-in",
        "triage_category": "non-urgent",
        "wait_triage_min": 5,
        "wait_doctor_min": 20,
        "ed_los_hrs": 1.5,
        "boarding_hrs": None,
        "left_without_being_seen": 1,
        "doctor_patient_ratio": None,
        "nurse_patient_ratio": None,
        "patient_satisfaction": None,
        "disposition": "discharged",
        "year": 2024,
    }
    _, encounter_fields = map_ed_overcrowding_row(row)
    assert encounter_fields["boarding_hours"] is None
    assert encounter_fields["left_without_being_seen"] is True


def test_map_triage_systems_row_produces_expected_fields():
    row = {
        "age": 8,
        "sex": "male",
        "patient_type": "pediatric",
        "assigned_category": "emergent",
        "time_to_triage_min": 3,
        "actual_wait_min": 25,
        "los_hours": 2.8,
        "disposition": "admitted",
        "year": 2023,
    }
    patient_fields, encounter_fields = map_triage_systems_row(row)

    assert patient_fields == {"age": 8, "gender": "male"}
    assert encounter_fields["source_dataset"] == "triage_systems"
    assert encounter_fields["patient_type"] == "pediatric"
    assert encounter_fields["triage_category"] == "emergent"
    assert encounter_fields["wait_triage_minutes"] == 3
    assert encounter_fields["wait_doctor_minutes"] == 25
    assert encounter_fields["length_of_stay_hours"] == 2.8
    assert encounter_fields["disposition"] == "admitted"
    assert encounter_fields["year"] == 2023
    assert encounter_fields["arrival_mode"] is None
    assert encounter_fields["boarding_hours"] is None
    assert encounter_fields["satisfaction_rating"] is None
