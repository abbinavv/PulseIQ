import statistics

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.encounter import Encounter


def get_sankey_flow(db: Session) -> list[dict]:
    rows = (
        db.query(
            Encounter.arrival_mode,
            Encounter.triage_category,
            Encounter.disposition,
            func.count(Encounter.encounter_id),
        )
        .filter(Encounter.arrival_mode.isnot(None))
        .group_by(Encounter.arrival_mode, Encounter.triage_category, Encounter.disposition)
        .all()
    )
    return [
        {"arrival_mode": arrival, "triage_category": triage, "disposition": disp, "count": count}
        for arrival, triage, disp, count in rows
    ]


def get_bottlenecks(db: Session) -> list[dict]:
    all_los = [
        los
        for (los,) in db.query(Encounter.length_of_stay_hours)
        .filter(Encounter.length_of_stay_hours.isnot(None))
        .all()
    ]
    if not all_los:
        return []

    overall_median = statistics.median(all_los)
    if overall_median == 0:
        return []

    patient_type_rows = (
        db.query(Encounter.patient_type, func.avg(Encounter.length_of_stay_hours))
        .filter(Encounter.patient_type.isnot(None), Encounter.length_of_stay_hours.isnot(None))
        .group_by(Encounter.patient_type)
        .all()
    )

    results = []
    for patient_type, cohort_avg in patient_type_rows:
        cohort_avg = float(cohort_avg)
        ratio = cohort_avg / overall_median
        if ratio > 1.5:
            results.append(
                {
                    "patient_type": patient_type,
                    "metric": "length_of_stay_hours",
                    "cohort_avg": cohort_avg,
                    "overall_median": overall_median,
                    "ratio": ratio,
                }
            )
    return results


def get_cohort(
    db: Session,
    patient_type: str | None = None,
    triage_category: str | None = None,
    arrival_mode: str | None = None,
) -> dict:
    query = db.query(Encounter)
    if patient_type is not None:
        query = query.filter(Encounter.patient_type == patient_type)
    if triage_category is not None:
        query = query.filter(Encounter.triage_category == triage_category)
    if arrival_mode is not None:
        query = query.filter(Encounter.arrival_mode == arrival_mode)

    filtered_count = query.count()

    # avg_wait_minutes and avg_los_hours share exactly the same filter set
    # (the caller-supplied cohort filters, with no additional per-metric
    # WHERE clause), so they can be combined into a single aggregate query
    # without changing which rows feed either average.
    avg_wait, avg_los = query.with_entities(
        func.avg(Encounter.wait_triage_minutes),
        func.avg(Encounter.length_of_stay_hours),
    ).first()

    # satisfaction_rating needs its own NOT NULL + GROUP BY query since folding
    # that filter into the averages above would silently exclude rows whose
    # satisfaction_rating is null from the wait/LOS averages too.
    satisfaction_rows = (
        query.with_entities(Encounter.satisfaction_rating, func.count(Encounter.encounter_id))
        .filter(Encounter.satisfaction_rating.isnot(None))
        .group_by(Encounter.satisfaction_rating)
        .order_by(func.count(Encounter.encounter_id).desc())
        .all()
    )
    most_common_satisfaction = satisfaction_rows[0][0] if satisfaction_rows else None

    return {
        "filtered_count": filtered_count,
        "avg_wait_minutes": float(avg_wait) if avg_wait is not None else None,
        "avg_los_hours": float(avg_los) if avg_los is not None else None,
        "avg_satisfaction": most_common_satisfaction,
    }
