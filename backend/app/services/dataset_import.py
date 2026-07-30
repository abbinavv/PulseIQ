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
    # NOTE: this idempotency check only looks at whether ANY rows exist for
    # this source_dataset. If a previous run crashed partway through (e.g.
    # after importing 4,000 of 10,000 rows), the except block below deletes
    # those partial rows and re-raises so a re-run starts clean rather than
    # silently treating a truncated import as "done". If partial rows are
    # ever left behind despite that safeguard (e.g. the process is killed
    # with SIGKILL before the except block can run), they must be deleted
    # manually before re-running the import, since this check cannot tell
    # a truncated import apart from a complete one.
    existing_count = (
        db.query(Encounter).filter(Encounter.source_dataset == source_dataset).count()
    )
    if existing_count > 0:
        return 0

    from datasets import load_dataset

    try:
        hf_dataset = load_dataset(dataset_name, split="train")
    except Exception as exc:
        print(f"ERROR: failed to load dataset '{dataset_name}' from HuggingFace: {exc}")
        raise

    imported = 0
    patient_ids: list = []
    try:
        for row in hf_dataset:
            patient_fields, encounter_fields = mapper(row)
            patient = Patient(**patient_fields)
            db.add(patient)
            db.flush()
            patient_ids.append(patient.patient_id)

            encounter = Encounter(patient_id=patient.patient_id, **encounter_fields)
            db.add(encounter)
            imported += 1

            if imported % 1000 == 0:
                db.commit()

        db.commit()
    except Exception:
        # Roll back any uncommitted rows from this batch, then explicitly
        # delete rows already committed for this source_dataset (both the
        # encounters and the patients created alongside them) so a re-run
        # starts from a clean slate instead of resuming on top of a
        # truncated import.
        db.rollback()
        db.query(Encounter).filter(Encounter.source_dataset == source_dataset).delete()
        if patient_ids:
            db.query(Patient).filter(Patient.patient_id.in_(patient_ids)).delete(
                synchronize_session=False
            )
        db.commit()
        raise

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
