from sqlalchemy.orm import Session

from app.models.encounter import Encounter
from app.models.patient import Patient

ED_OVERCROWDING_DATASET = "electricsheepafrica/africa-synth-health-system-emergency-department-overcrowding-all"
TRIAGE_SYSTEMS_DATASET = "electricsheepafrica/africa-synth-health-system-emergency-triage-systems-all"


def map_ed_overcrowding_row(row: dict) -> tuple[dict, dict]:
    patient_fields = {"age": row.get("age"), "gender": row.get("sex")}
    encounter_fields = {
        "source_dataset": "ed_overcrowding",
        "patient_type": None,
        "arrival_mode": row.get("arrival_mode"),
        "triage_category": row.get("triage_category"),
        "wait_triage_minutes": row.get("wait_triage_min"),
        "wait_doctor_minutes": row.get("wait_doctor_min"),
        "length_of_stay_hours": row.get("ed_los_hrs"),
        "boarding_hours": row.get("boarding_hrs"),
        "left_without_being_seen": bool(row["left_without_being_seen"])
        if row.get("left_without_being_seen") is not None
        else None,
        "doctor_patient_ratio": row.get("doctor_patient_ratio"),
        "nurse_patient_ratio": row.get("nurse_patient_ratio"),
        "satisfaction_rating": row.get("patient_satisfaction"),
        "disposition": row.get("disposition"),
        "year": row.get("year"),
    }
    return patient_fields, encounter_fields


def map_triage_systems_row(row: dict) -> tuple[dict, dict]:
    patient_fields = {"age": row.get("age"), "gender": row.get("sex")}
    encounter_fields = {
        "source_dataset": "triage_systems",
        "patient_type": row.get("patient_type"),
        "arrival_mode": None,
        "triage_category": row.get("assigned_category"),
        "wait_triage_minutes": row.get("time_to_triage_min"),
        "wait_doctor_minutes": row.get("actual_wait_min"),
        "length_of_stay_hours": row.get("los_hours"),
        "boarding_hours": None,
        "left_without_being_seen": None,
        "doctor_patient_ratio": None,
        "nurse_patient_ratio": None,
        "satisfaction_rating": None,
        "disposition": row.get("disposition"),
        "year": row.get("year"),
    }
    return patient_fields, encounter_fields


def _import_source(db: Session, source_dataset: str, dataset_name: str, mapper) -> int:
    existing_count = (
        db.query(Encounter).filter(Encounter.source_dataset == source_dataset).count()
    )
    if existing_count > 0:
        return 0

    from datasets import load_dataset

    hf_dataset = load_dataset(dataset_name, split="train")

    imported = 0
    for row in hf_dataset:
        patient_fields, encounter_fields = mapper(row)
        patient = Patient(**patient_fields)
        db.add(patient)
        db.flush()

        encounter = Encounter(patient_id=patient.patient_id, **encounter_fields)
        db.add(encounter)
        imported += 1

        if imported % 1000 == 0:
            db.commit()

    db.commit()
    return imported


def import_datasets(db: Session) -> dict[str, int]:
    results = {}

    count = _import_source(db, "ed_overcrowding", ED_OVERCROWDING_DATASET, map_ed_overcrowding_row)
    if count > 0:
        results["ed_overcrowding"] = count

    count = _import_source(db, "triage_systems", TRIAGE_SYSTEMS_DATASET, map_triage_systems_row)
    if count > 0:
        results["triage_systems"] = count

    return results


if __name__ == "__main__":
    from app.db.session import SessionLocal

    session = SessionLocal()
    try:
        summary = import_datasets(session)
        if summary:
            for source, count in summary.items():
                print(f"Imported {count} rows for source '{source}'")
        else:
            print("No new data imported — all sources already present")
    finally:
        session.close()
