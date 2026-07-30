from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models.encounter import Encounter


def get_dashboard_kpis(db: Session) -> dict:
    # left_without_being_seen is only populated for ed_overcrowding rows, not
    # triage_systems rows, so its rate must be computed with its own
    # WHERE-filtered query — folding that filter into the query below would
    # silently exclude all triage_systems rows from the other averages too.
    averages_row = db.query(
        func.avg(Encounter.wait_triage_minutes),
        func.avg(Encounter.wait_doctor_minutes),
        func.avg(Encounter.length_of_stay_hours),
        func.avg(Encounter.boarding_hours),
        func.avg(Encounter.doctor_patient_ratio),
    ).first()
    avg_wait_triage, avg_wait_doctor, avg_los, avg_boarding, avg_doctor_ratio = averages_row

    lwbs_row = db.query(
        func.avg(case((Encounter.left_without_being_seen.is_(True), 1.0), else_=0.0))
    ).filter(Encounter.left_without_being_seen.isnot(None)).scalar()

    patient_type_rows = (
        db.query(Encounter.patient_type, func.count(Encounter.encounter_id))
        .filter(Encounter.patient_type.isnot(None))
        .group_by(Encounter.patient_type)
        .all()
    )

    return {
        "avg_wait_triage_minutes": float(avg_wait_triage) if avg_wait_triage is not None else None,
        "avg_wait_doctor_minutes": float(avg_wait_doctor) if avg_wait_doctor is not None else None,
        "avg_length_of_stay_hours": float(avg_los) if avg_los is not None else None,
        "avg_boarding_hours": float(avg_boarding) if avg_boarding is not None else None,
        "lwbs_rate": float(lwbs_row) if lwbs_row is not None else None,
        "avg_doctor_patient_ratio": float(avg_doctor_ratio) if avg_doctor_ratio is not None else None,
        "encounters_by_patient_type": {pt: count for pt, count in patient_type_rows},
    }


def get_time_pattern_chart(db: Session) -> list[dict]:
    rows = (
        db.query(Encounter.triage_category, func.count(Encounter.encounter_id))
        .group_by(Encounter.triage_category)
        .all()
    )
    return [{"triage_category": category, "count": count} for category, count in rows]


def get_patient_type_radar(db: Session) -> list[dict]:
    rows = (
        db.query(
            Encounter.patient_type,
            func.avg(Encounter.wait_triage_minutes),
            func.avg(Encounter.length_of_stay_hours),
        )
        .filter(Encounter.patient_type.isnot(None))
        .group_by(Encounter.patient_type)
        .all()
    )
    return [
        {
            "patient_type": patient_type,
            "avg_wait_minutes": float(avg_wait) if avg_wait is not None else None,
            "avg_los_hours": float(avg_los) if avg_los is not None else None,
        }
        for patient_type, avg_wait, avg_los in rows
    ]


def get_wait_time_distribution(db: Session) -> list[dict]:
    bucket_expr = (func.floor(Encounter.wait_triage_minutes / 10) * 10).label("bucket_min")
    rows = (
        db.query(Encounter.triage_category, bucket_expr, func.count(Encounter.encounter_id))
        .filter(Encounter.wait_triage_minutes.isnot(None))
        .group_by(Encounter.triage_category, bucket_expr)
        .order_by(bucket_expr)
        .all()
    )
    return [
        {
            "triage_category": category,
            "bucket_min": int(bucket_min),
            "bucket_max": int(bucket_min) + 10,
            "count": count,
        }
        for category, bucket_min, count in rows
    ]
