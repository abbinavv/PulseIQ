# Phase 2: Dashboard & Patient Flow Analytics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Module 1 (Hospital Operations Dashboard) and Module 2 (Patient Flow Analytics) on real emergency-department data imported from two HuggingFace datasets, replacing Phase 1's placeholder dashboard with real KPIs, charts, and a patient-flow analytics page.

**Architecture:** New `Patient`/`Encounter` SQLAlchemy models + Alembic migration extend Phase 1's schema. A one-time idempotent import script pulls two HuggingFace datasets, cleans them, and loads them into `encounters`. An `analytics_service.py` computes KPIs/chart data via plain SQL aggregation (no caching layer). New FastAPI routes under `/api/v1/dashboard` and `/api/v1/patient-flow` expose this data, reusing Phase 1's `get_current_user` auth dependency. Two new Next.js pages render the data with Apache ECharts.

**Tech Stack:** SQLAlchemy 2.0, Alembic, HuggingFace `datasets` library, FastAPI, pytest + Testcontainers, Next.js App Router, `echarts-for-react`.

## Global Constraints

- All new API routes live under `/api/v1/...`, following the existing router-mounting pattern in `backend/app/api/v1/router.py`.
- All new routes require authentication via the existing `Depends(get_current_user)` dependency from `backend/app/api/deps.py` — no new auth mechanism.
- `encounters.source_dataset` must be exactly one of `'ed_overcrowding'` or `'triage_systems'` (enforced by a DB CHECK constraint).
- No fabricated data: any KPI without a real backing column must be omitted from the API response entirely, never filled with a placeholder or fake value.
- The import script must be idempotent — running it twice must not create duplicate rows.
- Every `created_at` timestamp column uses `DateTime(timezone=True)`, matching the Phase 1 hardening fix (never a naive `DateTime`).
- Never add a "Co-Authored-By" trailer or any co-author line to any commit message. Plain commit messages only.
- Backend tests use Testcontainers against a real ephemeral Postgres (`timescale/timescaledb-ha:pg16`) — no mocked DB layer, matching Phase 1's established pattern. Use the `postgresql+psycopg2://` → `postgresql+psycopg://` URL replacement (not `postgresql://` → `postgresql+psycopg://`) when connecting to a Testcontainers instance, since testcontainers 4.15.0 in this environment returns psycopg2-style URLs and only psycopg v3 is installed.
- `uv` is at `/Users/main/.local/bin/uv`, not on default PATH. `pnpm` is installed globally. Docker Compose's postgres+redis services must be running (`docker compose up -d` from the repo root) for backend tests and the import script to work.
- Run all backend commands from the `backend/` directory, all frontend commands from the `frontend/` directory.

---

## Task 1: Patient & Encounter Models + Migration

**Files:**
- Create: `backend/app/models/patient.py`
- Create: `backend/app/models/encounter.py`
- Modify: `backend/app/models/__init__.py`
- Create: `backend/alembic/versions/0002_patient_encounter_tables.py`
- Create: `backend/tests/test_encounter_models.py`

**Interfaces:**
- Consumes: `app.db.base.Base` (existing, from Phase 1)
- Produces: `app.models.patient.Patient` (columns: `patient_id: uuid.UUID`, `age: int | None`, `gender: str | None`, `created_at: datetime`); `app.models.encounter.Encounter` (columns: `encounter_id: uuid.UUID`, `patient_id: uuid.UUID | None`, `source_dataset: str`, `patient_type: str | None`, `arrival_mode: str | None`, `triage_category: str | None`, `wait_triage_minutes: int | None`, `wait_doctor_minutes: int | None`, `length_of_stay_hours: float | None`, `boarding_hours: float | None`, `left_without_being_seen: bool | None`, `doctor_patient_ratio: float | None`, `nurse_patient_ratio: float | None`, `satisfaction_rating: str | None`, `disposition: str | None`, `year: int | None`, `created_at: datetime`). These exact column names and types are relied on by every later task's queries.

- [ ] **Step 1: Write the failing test**

`backend/tests/test_encounter_models.py`:
```python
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
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd backend && export PATH="$HOME/.local/bin:$PATH" && uv run pytest tests/test_encounter_models.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.models.encounter'`.

- [ ] **Step 3: Write `app/models/patient.py`**

```python
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Patient(Base):
    __tablename__ = "patients"

    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str | None] = mapped_column(String, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

- [ ] **Step 4: Write `app/models/encounter.py`**

```python
import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Encounter(Base):
    __tablename__ = "encounters"
    __table_args__ = (
        CheckConstraint(
            "source_dataset IN ('ed_overcrowding', 'triage_systems')",
            name="chk_source_dataset",
        ),
        Index("ix_encounters_patient_type", "patient_type"),
        Index("ix_encounters_source_dataset", "source_dataset"),
    )

    encounter_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    patient_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patients.patient_id", ondelete="SET NULL"), nullable=True
    )
    source_dataset: Mapped[str] = mapped_column(String, nullable=False)
    patient_type: Mapped[str | None] = mapped_column(String, nullable=True)
    arrival_mode: Mapped[str | None] = mapped_column(String, nullable=True)
    triage_category: Mapped[str | None] = mapped_column(String, nullable=True)
    wait_triage_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    wait_doctor_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    length_of_stay_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    boarding_hours: Mapped[float | None] = mapped_column(Float, nullable=True)
    left_without_being_seen: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    doctor_patient_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    nurse_patient_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    satisfaction_rating: Mapped[str | None] = mapped_column(String, nullable=True)
    disposition: Mapped[str | None] = mapped_column(String, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

- [ ] **Step 5: Update `app/models/__init__.py`** to re-export the new models (so Alembic autogenerate picks them up via `Base.metadata`)

```python
from app.models.audit_log import AuditLog
from app.models.department import Department
from app.models.encounter import Encounter
from app.models.patient import Patient
from app.models.user import User, UserRole

__all__ = ["AuditLog", "Department", "Encounter", "Patient", "User", "UserRole"]
```

- [ ] **Step 6: Run test to verify it passes**

```bash
uv run pytest tests/test_encounter_models.py -v
```

Expected: PASS — `3 passed`.

- [ ] **Step 7: Generate the Alembic migration**

```bash
uv run alembic revision --autogenerate -m "add patient and encounter tables"
mv alembic/versions/*_add_patient_and_encounter_tables.py alembic/versions/0002_patient_encounter_tables.py
```

- [ ] **Step 8: Manually review the generated migration file** — open `alembic/versions/0002_patient_encounter_tables.py` and verify: both tables use `sa.DateTime(timezone=True)` for `created_at` (not bare `sa.DateTime()`), the `chk_source_dataset` CHECK constraint is present, both indexes (`ix_encounters_patient_type`, `ix_encounters_source_dataset`) are created, and the `patient_id` foreign key has `ondelete="SET NULL"`. Fix any discrepancy directly in this file before proceeding.

- [ ] **Step 9: Apply the migration to the local dev database**

```bash
uv run alembic upgrade head
```

Expected: output ending in `Running upgrade 0001 -> 0002, add patient and encounter tables`.

- [ ] **Step 10: Verify tables exist**

```bash
docker compose exec postgres psql -U pulseiq -d pulseiq -c "\dt"
```

Expected: lists `patients` and `encounters` alongside the existing Phase 1 tables.

- [ ] **Step 11: Run the full backend test suite to check for regressions**

```bash
uv run pytest -v
```

Expected: all existing tests plus the 3 new ones pass.

- [ ] **Step 12: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add backend/app/models/patient.py backend/app/models/encounter.py backend/app/models/__init__.py
git add backend/alembic/versions/0002_patient_encounter_tables.py backend/tests/test_encounter_models.py
git commit -m "feat: add Patient and Encounter models with migration"
```

---

## Task 2: Dataset Import Script

**Files:**
- Create: `backend/app/services/dataset_import.py`
- Create: `backend/tests/test_dataset_import.py`

**Interfaces:**
- Consumes: `app.db.session.SessionLocal` (existing), `app.models.patient.Patient`, `app.models.encounter.Encounter` (Task 1)
- Produces: `map_ed_overcrowding_row(row: dict) -> tuple[dict, dict]` (returns `(patient_fields, encounter_fields)` dicts ready for model construction); `map_triage_systems_row(row: dict) -> tuple[dict, dict]` (same shape); `import_datasets(db: Session) -> dict[str, int]` (returns counts imported per source, e.g. `{"ed_overcrowding": 10000, "triage_systems": 30000}`, or `{}` for sources already present — idempotent).

- [ ] **Step 1: Add the `datasets` dependency**

```bash
cd backend && export PATH="$HOME/.local/bin:$PATH" && uv add datasets
```

Expected: `pyproject.toml` and `uv.lock` updated with the `datasets` package.

- [ ] **Step 2: Write the failing tests for the column-mapping functions** (these don't need network access — they test pure functions against a hand-built row dict matching each source's known schema)

`backend/tests/test_dataset_import.py`:
```python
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
```

- [ ] **Step 3: Run tests to verify they fail**

```bash
uv run pytest tests/test_dataset_import.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.dataset_import'`.

- [ ] **Step 4: Write `app/services/dataset_import.py`**

```python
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
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
uv run pytest tests/test_dataset_import.py -v
```

Expected: PASS — `4 passed`.

- [ ] **Step 6: Run the actual import against the local dev database** (this requires network access to HuggingFace and will take a few minutes to download ~40k rows)

```bash
uv run python -m app.services.dataset_import
```

Expected: `Imported 10000 rows for source 'ed_overcrowding'` and `Imported 30000 rows for source 'triage_systems'` (exact counts may vary slightly by dataset version — any substantial non-zero count for both sources is correct).

- [ ] **Step 7: Verify idempotency — run it again**

```bash
uv run python -m app.services.dataset_import
```

Expected: `No new data imported — all sources already present`.

- [ ] **Step 8: Verify row counts in the database**

```bash
docker compose exec postgres psql -U pulseiq -d pulseiq -c "SELECT source_dataset, COUNT(*) FROM encounters GROUP BY source_dataset;"
```

Expected: two rows, one per `source_dataset`, with substantial counts (thousands each).

- [ ] **Step 9: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add backend/pyproject.toml backend/uv.lock backend/app/services/dataset_import.py backend/tests/test_dataset_import.py
git commit -m "feat: add dataset import script for ED overcrowding and triage systems data"
```

---

## Task 3: Analytics Service — KPI Aggregation

**Files:**
- Create: `backend/app/services/analytics_service.py`
- Create: `backend/tests/test_analytics_service.py`

**Interfaces:**
- Consumes: `app.models.encounter.Encounter` (Task 1)
- Produces: `get_dashboard_kpis(db: Session) -> dict` (returns `{"avg_wait_triage_minutes": float | None, "avg_wait_doctor_minutes": float | None, "avg_length_of_stay_hours": float | None, "avg_boarding_hours": float | None, "lwbs_rate": float | None, "avg_doctor_patient_ratio": float | None, "encounters_by_patient_type": dict[str, int]}` — any metric with zero backing rows returns `None`, never `0` or a fabricated value); `get_time_pattern_chart(db: Session) -> list[dict]` (each dict: `{"triage_category": str | None, "count": int}` grouped by triage category, since neither source has real day/time fields — see Task note below); `get_patient_type_radar(db: Session) -> list[dict]` (each dict: `{"patient_type": str, "avg_wait_minutes": float, "avg_los_hours": float}`); `get_wait_time_distribution(db: Session) -> list[dict]` (each dict: `{"triage_category": str | None, "bucket_min": int, "bucket_max": int, "count": int}`).

**Important design correction from the plan's parent spec:** the design doc's "time-pattern" chart assumed `time_of_day`/`day_of_week` fields exist in the data. On closer inspection of the confirmed dataset schema (Task 2's mapper functions), neither dataset actually exposes those fields in a form this plan imports — only `triage_category` and `year` are reliably present across both sources. This task therefore implements `get_time_pattern_chart` as a grouping by `triage_category` instead (renamed conceptually to a "encounters by triage category" chart), which is the closest real, available substitute. This keeps the "no fabricated data" constraint intact. The frontend task (Task 5) reflects this corrected chart meaning.

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_analytics_service.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_analytics_service.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.analytics_service'`.

- [ ] **Step 3: Write `app/services/analytics_service.py`**

```python
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models.encounter import Encounter


def get_dashboard_kpis(db: Session) -> dict:
    row = db.query(
        func.avg(Encounter.wait_triage_minutes),
        func.avg(Encounter.wait_doctor_minutes),
        func.avg(Encounter.length_of_stay_hours),
        func.avg(Encounter.boarding_hours),
        func.avg(case((Encounter.left_without_being_seen.is_(True), 1.0), else_=0.0)),
        func.avg(Encounter.doctor_patient_ratio),
    ).filter(Encounter.left_without_being_seen.isnot(None)).first()

    lwbs_row = db.query(
        func.avg(case((Encounter.left_without_being_seen.is_(True), 1.0), else_=0.0))
    ).filter(Encounter.left_without_being_seen.isnot(None)).scalar()

    avg_wait_triage = db.query(func.avg(Encounter.wait_triage_minutes)).scalar()
    avg_wait_doctor = db.query(func.avg(Encounter.wait_doctor_minutes)).scalar()
    avg_los = db.query(func.avg(Encounter.length_of_stay_hours)).scalar()
    avg_boarding = db.query(func.avg(Encounter.boarding_hours)).scalar()
    avg_doctor_ratio = db.query(func.avg(Encounter.doctor_patient_ratio)).scalar()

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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/test_analytics_service.py -v
```

Expected: PASS — `7 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/analytics_service.py backend/tests/test_analytics_service.py
git commit -m "feat: add analytics service with dashboard KPI and chart aggregation"
```

---

## Task 4: Patient Flow Service — Sankey, Bottlenecks, Cohorts

**Files:**
- Create: `backend/app/services/patient_flow_service.py`
- Create: `backend/tests/test_patient_flow_service.py`

**Interfaces:**
- Consumes: `app.models.encounter.Encounter` (Task 1)
- Produces: `get_sankey_flow(db: Session) -> list[dict]` (each dict: `{"arrival_mode": str | None, "triage_category": str | None, "disposition": str | None, "count": int}`); `get_bottlenecks(db: Session) -> list[dict]` (each dict: `{"patient_type": str, "metric": str, "cohort_avg": float, "overall_median": float, "ratio": float}`, only including rows where `ratio > 1.5`); `get_cohort(db: Session, patient_type: str | None = None, triage_category: str | None = None, arrival_mode: str | None = None) -> dict` (returns `{"filtered_count": int, "avg_wait_minutes": float | None, "avg_los_hours": float | None, "avg_satisfaction": str | None}` — note `avg_satisfaction` stays `str | None` since satisfaction is a categorical rating, not numeric, so no averaging is done; it returns the most common rating or `None`).

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_patient_flow_service.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_patient_flow_service.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.services.patient_flow_service'`.

- [ ] **Step 3: Write `app/services/patient_flow_service.py`**

```python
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
    avg_wait = query.with_entities(func.avg(Encounter.wait_triage_minutes)).scalar()
    avg_los = query.with_entities(func.avg(Encounter.length_of_stay_hours)).scalar()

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
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/test_patient_flow_service.py -v
```

Expected: PASS — `5 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/patient_flow_service.py backend/tests/test_patient_flow_service.py
git commit -m "feat: add patient flow service with sankey, bottleneck, and cohort queries"
```

---

## Task 5: Response Schemas & API Routes

**Files:**
- Create: `backend/app/schemas/dashboard.py`
- Create: `backend/app/schemas/patient_flow.py`
- Create: `backend/app/api/v1/dashboard.py`
- Create: `backend/app/api/v1/patient_flow.py`
- Modify: `backend/app/api/v1/router.py`
- Create: `backend/tests/test_dashboard_routes.py`
- Create: `backend/tests/test_patient_flow_routes.py`

**Interfaces:**
- Consumes: `app.services.analytics_service.*` (Task 3), `app.services.patient_flow_service.*` (Task 4), `app.api.deps.get_current_user` (existing, Phase 1), `app.db.session.get_db` (existing)
- Produces: `GET /api/v1/dashboard/kpis`, `GET /api/v1/dashboard/charts/time-pattern`, `GET /api/v1/dashboard/charts/patient-type-radar`, `GET /api/v1/dashboard/charts/wait-time-distribution`, `GET /api/v1/patient-flow/sankey`, `GET /api/v1/patient-flow/bottlenecks`, `GET /api/v1/patient-flow/cohorts?patient_type=&triage_category=&arrival_mode=` — all requiring a valid Bearer token (401 without one).

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_dashboard_routes.py`:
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
from app.models.encounter import Encounter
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
        email="analyst@hospital.org",
        hashed_password=hash_password("password123"),
        full_name="Data Analyst",
        role=UserRole.DATA_ANALYST,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user_id=user.user_id, role=user.role.value, department_id=None)
    yield {"Authorization": f"Bearer {token}"}
    db.query(Encounter).delete()
    db.delete(user)
    db.commit()
    db.close()


def test_dashboard_kpis_requires_auth(client):
    response = client.get("/api/v1/dashboard/kpis")
    assert response.status_code == 401


def test_dashboard_kpis_returns_data(client, auth_headers, engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    db.add(Encounter(source_dataset="ed_overcrowding", wait_triage_minutes=10, wait_doctor_minutes=20))
    db.commit()
    db.close()

    response = client.get("/api/v1/dashboard/kpis", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert "avg_wait_triage_minutes" in body
    assert "encounters_by_patient_type" in body


def test_dashboard_time_pattern_chart(client, auth_headers):
    response = client.get("/api/v1/dashboard/charts/time-pattern", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_dashboard_patient_type_radar(client, auth_headers):
    response = client.get("/api/v1/dashboard/charts/patient-type-radar", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_dashboard_wait_time_distribution(client, auth_headers):
    response = client.get("/api/v1/dashboard/charts/wait-time-distribution", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)
```

`backend/tests/test_patient_flow_routes.py`:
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
from app.models.encounter import Encounter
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
        email="analyst2@hospital.org",
        hashed_password=hash_password("password123"),
        full_name="Data Analyst Two",
        role=UserRole.DATA_ANALYST,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user_id=user.user_id, role=user.role.value, department_id=None)
    yield {"Authorization": f"Bearer {token}"}
    db.query(Encounter).delete()
    db.delete(user)
    db.commit()
    db.close()


def test_sankey_requires_auth(client):
    response = client.get("/api/v1/patient-flow/sankey")
    assert response.status_code == 401


def test_sankey_returns_data(client, auth_headers, engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    db.add(Encounter(source_dataset="ed_overcrowding", arrival_mode="ambulance", triage_category="urgent", disposition="admitted"))
    db.commit()
    db.close()

    response = client.get("/api/v1/patient-flow/sankey", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_bottlenecks_returns_data(client, auth_headers):
    response = client.get("/api/v1/patient-flow/bottlenecks", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_cohorts_with_query_params(client, auth_headers, engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    db.add(Encounter(source_dataset="triage_systems", patient_type="pediatric", wait_triage_minutes=10))
    db.commit()
    db.close()

    response = client.get("/api/v1/patient-flow/cohorts?patient_type=pediatric", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["filtered_count"] == 1
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_dashboard_routes.py tests/test_patient_flow_routes.py -v
```

Expected: FAIL — `404 Not Found` for all routes (they don't exist yet).

- [ ] **Step 3: Write `app/schemas/dashboard.py`**

```python
from pydantic import BaseModel


class DashboardKPIs(BaseModel):
    avg_wait_triage_minutes: float | None
    avg_wait_doctor_minutes: float | None
    avg_length_of_stay_hours: float | None
    avg_boarding_hours: float | None
    lwbs_rate: float | None
    avg_doctor_patient_ratio: float | None
    encounters_by_patient_type: dict[str, int]


class TimePatternRow(BaseModel):
    triage_category: str | None
    count: int


class PatientTypeRadarRow(BaseModel):
    patient_type: str
    avg_wait_minutes: float | None
    avg_los_hours: float | None


class WaitTimeDistributionRow(BaseModel):
    triage_category: str | None
    bucket_min: int
    bucket_max: int
    count: int
```

- [ ] **Step 4: Write `app/schemas/patient_flow.py`**

```python
from pydantic import BaseModel


class SankeyRow(BaseModel):
    arrival_mode: str | None
    triage_category: str | None
    disposition: str | None
    count: int


class BottleneckRow(BaseModel):
    patient_type: str
    metric: str
    cohort_avg: float
    overall_median: float
    ratio: float


class CohortResponse(BaseModel):
    filtered_count: int
    avg_wait_minutes: float | None
    avg_los_hours: float | None
    avg_satisfaction: str | None
```

- [ ] **Step 5: Write `app/api/v1/dashboard.py`**

```python
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.dashboard import (
    DashboardKPIs,
    PatientTypeRadarRow,
    TimePatternRow,
    WaitTimeDistributionRow,
)
from app.services.analytics_service import (
    get_dashboard_kpis,
    get_patient_type_radar,
    get_time_pattern_chart,
    get_wait_time_distribution,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/kpis", response_model=DashboardKPIs)
def kpis(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DashboardKPIs:
    return DashboardKPIs(**get_dashboard_kpis(db))


@router.get("/charts/time-pattern", response_model=list[TimePatternRow])
def time_pattern(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TimePatternRow]:
    return [TimePatternRow(**row) for row in get_time_pattern_chart(db)]


@router.get("/charts/patient-type-radar", response_model=list[PatientTypeRadarRow])
def patient_type_radar(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PatientTypeRadarRow]:
    return [PatientTypeRadarRow(**row) for row in get_patient_type_radar(db)]


@router.get("/charts/wait-time-distribution", response_model=list[WaitTimeDistributionRow])
def wait_time_distribution(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[WaitTimeDistributionRow]:
    return [WaitTimeDistributionRow(**row) for row in get_wait_time_distribution(db)]
```

- [ ] **Step 6: Write `app/api/v1/patient_flow.py`**

```python
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.patient_flow import BottleneckRow, CohortResponse, SankeyRow
from app.services.patient_flow_service import get_bottlenecks, get_cohort, get_sankey_flow

router = APIRouter(prefix="/patient-flow", tags=["patient-flow"])


@router.get("/sankey", response_model=list[SankeyRow])
def sankey(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SankeyRow]:
    return [SankeyRow(**row) for row in get_sankey_flow(db)]


@router.get("/bottlenecks", response_model=list[BottleneckRow])
def bottlenecks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[BottleneckRow]:
    return [BottleneckRow(**row) for row in get_bottlenecks(db)]


@router.get("/cohorts", response_model=CohortResponse)
def cohorts(
    patient_type: str | None = Query(default=None),
    triage_category: str | None = Query(default=None),
    arrival_mode: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CohortResponse:
    return CohortResponse(
        **get_cohort(
            db,
            patient_type=patient_type,
            triage_category=triage_category,
            arrival_mode=arrival_mode,
        )
    )
```

- [ ] **Step 7: Modify `app/api/v1/router.py`** to mount both new routers

```python
from fastapi import APIRouter

from app.api.v1 import auth, dashboard, patient_flow

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(patient_flow.router)
```

- [ ] **Step 8: Run tests to verify they pass**

```bash
uv run pytest tests/test_dashboard_routes.py tests/test_patient_flow_routes.py -v
```

Expected: PASS — `5 passed` and `4 passed`.

- [ ] **Step 9: Run the full backend test suite to check for regressions**

```bash
uv run pytest -v
```

Expected: all tests pass, no regressions.

- [ ] **Step 10: Commit**

```bash
git add backend/app/schemas/dashboard.py backend/app/schemas/patient_flow.py
git add backend/app/api/v1/dashboard.py backend/app/api/v1/patient_flow.py backend/app/api/v1/router.py
git add backend/tests/test_dashboard_routes.py backend/tests/test_patient_flow_routes.py
git commit -m "feat: add dashboard and patient-flow API routes"
```

---

## Task 6: Frontend Dependencies & Shared Chart Types

**Files:**
- Modify: `frontend/package.json` (via `pnpm add`)
- Create: `frontend/src/lib/analytics-api.ts`

**Interfaces:**
- Consumes: `apiClient` from `frontend/src/lib/api-client.ts` (existing)
- Produces: TypeScript types `DashboardKPIs`, `TimePatternRow`, `PatientTypeRadarRow`, `WaitTimeDistributionRow`, `SankeyRow`, `BottleneckRow`, `CohortResponse` (mirroring the backend Pydantic schemas from Task 5 field-for-field); async functions `fetchDashboardKPIs()`, `fetchTimePattern()`, `fetchPatientTypeRadar()`, `fetchWaitTimeDistribution()`, `fetchSankeyFlow()`, `fetchBottlenecks()`, `fetchCohort(filters)` that call the backend via a server-side fetch with the access token attached (mirroring the existing pattern in `frontend/src/app/dashboard/page.tsx`'s `getCurrentUser()`).

- [ ] **Step 1: Add the ECharts dependency**

```bash
cd frontend && pnpm add echarts echarts-for-react
```

Expected: `package.json` and `pnpm-lock.yaml` updated.

- [ ] **Step 2: Write `frontend/src/lib/analytics-api.ts`**

```typescript
import { cookies } from "next/headers";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface DashboardKPIs {
  avg_wait_triage_minutes: number | null;
  avg_wait_doctor_minutes: number | null;
  avg_length_of_stay_hours: number | null;
  avg_boarding_hours: number | null;
  lwbs_rate: number | null;
  avg_doctor_patient_ratio: number | null;
  encounters_by_patient_type: Record<string, number>;
}

export interface TimePatternRow {
  triage_category: string | null;
  count: number;
}

export interface PatientTypeRadarRow {
  patient_type: string;
  avg_wait_minutes: number | null;
  avg_los_hours: number | null;
}

export interface WaitTimeDistributionRow {
  triage_category: string | null;
  bucket_min: number;
  bucket_max: number;
  count: number;
}

export interface SankeyRow {
  arrival_mode: string | null;
  triage_category: string | null;
  disposition: string | null;
  count: number;
}

export interface BottleneckRow {
  patient_type: string;
  metric: string;
  cohort_avg: number;
  overall_median: number;
  ratio: number;
}

export interface CohortResponse {
  filtered_count: number;
  avg_wait_minutes: number | null;
  avg_los_hours: number | null;
  avg_satisfaction: string | null;
}

async function authorizedFetch<T>(path: string): Promise<T | null> {
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;
  if (!accessToken) return null;

  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });

  if (!response.ok) return null;
  return response.json();
}

export const fetchDashboardKPIs = () => authorizedFetch<DashboardKPIs>("/api/v1/dashboard/kpis");
export const fetchTimePattern = () => authorizedFetch<TimePatternRow[]>("/api/v1/dashboard/charts/time-pattern");
export const fetchPatientTypeRadar = () => authorizedFetch<PatientTypeRadarRow[]>("/api/v1/dashboard/charts/patient-type-radar");
export const fetchWaitTimeDistribution = () => authorizedFetch<WaitTimeDistributionRow[]>("/api/v1/dashboard/charts/wait-time-distribution");
export const fetchSankeyFlow = () => authorizedFetch<SankeyRow[]>("/api/v1/patient-flow/sankey");
export const fetchBottlenecks = () => authorizedFetch<BottleneckRow[]>("/api/v1/patient-flow/bottlenecks");

export function fetchCohort(filters: {
  patient_type?: string;
  triage_category?: string;
  arrival_mode?: string;
}) {
  const params = new URLSearchParams();
  if (filters.patient_type) params.set("patient_type", filters.patient_type);
  if (filters.triage_category) params.set("triage_category", filters.triage_category);
  if (filters.arrival_mode) params.set("arrival_mode", filters.arrival_mode);
  const query = params.toString();
  return authorizedFetch<CohortResponse>(`/api/v1/patient-flow/cohorts${query ? `?${query}` : ""}`);
}
```

- [ ] **Step 3: Verify TypeScript compiles cleanly**

```bash
pnpm exec tsc --noEmit
```

Expected: no errors.

- [ ] **Step 4: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add frontend/package.json frontend/pnpm-lock.yaml frontend/src/lib/analytics-api.ts
git commit -m "feat: add ECharts dependency and analytics API client"
```

---

## Task 7: Dashboard Page (Module 1)

**Files:**
- Modify: `frontend/src/app/dashboard/page.tsx` (replaces Phase 1's placeholder content)
- Create: `frontend/src/components/dashboard/kpi-card.tsx`
- Create: `frontend/src/components/dashboard/patient-type-radar-chart.tsx`
- Create: `frontend/src/components/dashboard/wait-time-histogram.tsx`
- Create: `frontend/src/components/dashboard/triage-category-chart.tsx`

**Interfaces:**
- Consumes: `fetchDashboardKPIs`, `fetchTimePattern`, `fetchPatientTypeRadar`, `fetchWaitTimeDistribution` and their types (Task 6)
- Produces: the rendered `/dashboard` page; `KPICard` component (props: `label: string`, `value: string`, `unavailable?: boolean`) — reused by any future dashboard KPI needs.

- [ ] **Step 1: Write `frontend/src/components/dashboard/kpi-card.tsx`**

```tsx
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface KPICardProps {
  label: string;
  value: string;
  unavailable?: boolean;
}

export function KPICard({ label, value, unavailable = false }: KPICardProps) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-muted-foreground">{label}</CardTitle>
      </CardHeader>
      <CardContent>
        {unavailable ? (
          <p className="text-sm italic text-muted-foreground">Requires richer data source</p>
        ) : (
          <p className="text-2xl font-bold">{value}</p>
        )}
      </CardContent>
    </Card>
  );
}
```

- [ ] **Step 2: Write `frontend/src/components/dashboard/patient-type-radar-chart.tsx`**

```tsx
"use client";

import ReactECharts from "echarts-for-react";

import type { PatientTypeRadarRow } from "@/lib/analytics-api";

export function PatientTypeRadarChart({ data }: { data: PatientTypeRadarRow[] }) {
  const maxWait = Math.max(...data.map((d) => d.avg_wait_minutes ?? 0), 1);
  const maxLos = Math.max(...data.map((d) => d.avg_los_hours ?? 0), 1);

  const option = {
    radar: {
      indicator: [
        { name: "Avg Wait (min)", max: maxWait },
        { name: "Avg LOS (hrs)", max: maxLos },
      ],
    },
    series: [
      {
        type: "radar",
        data: data.map((row) => ({
          value: [row.avg_wait_minutes ?? 0, row.avg_los_hours ?? 0],
          name: row.patient_type,
        })),
      },
    ],
    legend: { data: data.map((row) => row.patient_type) },
  };

  return <ReactECharts option={option} style={{ height: 320 }} />;
}
```

- [ ] **Step 3: Write `frontend/src/components/dashboard/wait-time-histogram.tsx`**

```tsx
"use client";

import ReactECharts from "echarts-for-react";

import type { WaitTimeDistributionRow } from "@/lib/analytics-api";

export function WaitTimeHistogram({ data }: { data: WaitTimeDistributionRow[] }) {
  const categories = Array.from(new Set(data.map((d) => `${d.bucket_min}-${d.bucket_max}`)));
  const triageCategories = Array.from(new Set(data.map((d) => d.triage_category ?? "unknown")));

  const series = triageCategories.map((triage) => ({
    name: triage,
    type: "bar",
    stack: "total",
    data: categories.map((bucket) => {
      const [bucketMin] = bucket.split("-").map(Number);
      const match = data.find(
        (d) => d.bucket_min === bucketMin && (d.triage_category ?? "unknown") === triage,
      );
      return match?.count ?? 0;
    }),
  }));

  const option = {
    xAxis: { type: "category", data: categories, name: "Wait time (min)" },
    yAxis: { type: "value", name: "Encounters" },
    series,
    legend: { data: triageCategories },
    tooltip: { trigger: "axis" },
  };

  return <ReactECharts option={option} style={{ height: 320 }} />;
}
```

- [ ] **Step 4: Write `frontend/src/components/dashboard/triage-category-chart.tsx`**

```tsx
"use client";

import ReactECharts from "echarts-for-react";

import type { TimePatternRow } from "@/lib/analytics-api";

export function TriageCategoryChart({ data }: { data: TimePatternRow[] }) {
  const option = {
    xAxis: { type: "category", data: data.map((d) => d.triage_category ?? "unknown") },
    yAxis: { type: "value", name: "Encounters" },
    series: [{ type: "bar", data: data.map((d) => d.count) }],
    tooltip: { trigger: "axis" },
  };

  return <ReactECharts option={option} style={{ height: 320 }} />;
}
```

- [ ] **Step 5: Replace `frontend/src/app/dashboard/page.tsx`** with the real dashboard (keeping the existing auth-guard pattern from Phase 1)

```tsx
import { redirect } from "next/navigation";

import { LogoutButton } from "@/components/logout-button";
import { KPICard } from "@/components/dashboard/kpi-card";
import { PatientTypeRadarChart } from "@/components/dashboard/patient-type-radar-chart";
import { WaitTimeHistogram } from "@/components/dashboard/wait-time-histogram";
import { TriageCategoryChart } from "@/components/dashboard/triage-category-chart";
import {
  fetchDashboardKPIs,
  fetchPatientTypeRadar,
  fetchTimePattern,
  fetchWaitTimeDistribution,
} from "@/lib/analytics-api";

interface CurrentUser {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  department_id: string | null;
}

async function getCurrentUser(): Promise<CurrentUser | null> {
  const { cookies } = await import("next/headers");
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;
  if (!accessToken) return null;

  const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });

  if (!response.ok) return null;
  return response.json();
}

function formatNumber(value: number | null, unit: string): string {
  return value !== null ? `${value.toFixed(1)} ${unit}` : "";
}

export default async function DashboardPage() {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }

  const [kpis, radar, waitDistribution, triagePattern] = await Promise.all([
    fetchDashboardKPIs(),
    fetchPatientTypeRadar(),
    fetchWaitTimeDistribution(),
    fetchTimePattern(),
  ]);

  return (
    <div className="p-8">
      <div className="flex items-start justify-between">
        <h1 className="text-2xl font-bold">Hospital Operations Dashboard</h1>
        <LogoutButton />
      </div>
      <p className="mt-2 text-sm text-muted-foreground">
        Signed in as <strong>{user.full_name}</strong> — role: <code>{user.role}</code>
      </p>

      <div className="mt-6 grid grid-cols-2 gap-4 md:grid-cols-4">
        <KPICard label="Avg Triage Wait" value={formatNumber(kpis?.avg_wait_triage_minutes ?? null, "min")} unavailable={!kpis || kpis.avg_wait_triage_minutes === null} />
        <KPICard label="Avg Doctor Wait" value={formatNumber(kpis?.avg_wait_doctor_minutes ?? null, "min")} unavailable={!kpis || kpis.avg_wait_doctor_minutes === null} />
        <KPICard label="Avg Length of Stay" value={formatNumber(kpis?.avg_length_of_stay_hours ?? null, "hrs")} unavailable={!kpis || kpis.avg_length_of_stay_hours === null} />
        <KPICard label="Avg Boarding Time" value={formatNumber(kpis?.avg_boarding_hours ?? null, "hrs")} unavailable={!kpis || kpis.avg_boarding_hours === null} />
        <KPICard label="Left Without Being Seen" value={kpis?.lwbs_rate !== null && kpis?.lwbs_rate !== undefined ? `${(kpis.lwbs_rate * 100).toFixed(1)}%` : ""} unavailable={!kpis || kpis.lwbs_rate === null} />
        <KPICard label="Doctor Utilization" value={formatNumber(kpis?.avg_doctor_patient_ratio ?? null, "ratio")} unavailable={!kpis || kpis.avg_doctor_patient_ratio === null} />
        <KPICard label="Bed Occupancy" value="" unavailable />
        <KPICard label="30-Day Readmission" value="" unavailable />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div>
          <h2 className="mb-2 text-lg font-semibold">Encounters by Patient Type</h2>
          {radar && radar.length > 0 ? <PatientTypeRadarChart data={radar} /> : <p className="text-sm text-muted-foreground">No data available</p>}
        </div>
        <div>
          <h2 className="mb-2 text-lg font-semibold">Wait Time Distribution</h2>
          {waitDistribution && waitDistribution.length > 0 ? <WaitTimeHistogram data={waitDistribution} /> : <p className="text-sm text-muted-foreground">No data available</p>}
        </div>
        <div className="lg:col-span-2">
          <h2 className="mb-2 text-lg font-semibold">Encounters by Triage Category</h2>
          {triagePattern && triagePattern.length > 0 ? <TriageCategoryChart data={triagePattern} /> : <p className="text-sm text-muted-foreground">No data available</p>}
        </div>
      </div>
    </div>
  );
}
```

- [ ] **Step 6: Verify TypeScript compiles and the app builds**

```bash
cd frontend
pnpm exec tsc --noEmit
pnpm build
```

Expected: both succeed with no errors.

- [ ] **Step 7: Manual verification** — start both backend and frontend, log in, confirm the dashboard renders KPI cards and charts with real numbers

```bash
cd /Users/main/Documents/PulseIQ/backend && export PATH="$HOME/.local/bin:$PATH" && uv run uvicorn app.main:app --reload --port 8000 &
cd /Users/main/Documents/PulseIQ/frontend && pnpm dev &
sleep 3
curl -s -c /tmp/pulseiq_cookies.txt -X POST http://localhost:3000/api/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@pulseiq.dev", "password": "changeme123"}'
curl -s -b /tmp/pulseiq_cookies.txt http://localhost:3000/dashboard | grep -o "Hospital Operations Dashboard"
```

Expected: `Hospital Operations Dashboard` printed, confirming the page renders. Stop background processes afterward (`pkill -f uvicorn`, `pkill -f "next dev"`).

- [ ] **Step 8: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add frontend/src/app/dashboard/page.tsx frontend/src/components/dashboard
git commit -m "feat: build real Module 1 dashboard with KPIs and charts"
```

---

## Task 8: Patient Flow Page (Module 2)

**Files:**
- Create: `frontend/src/app/patient-flow/page.tsx`
- Create: `frontend/src/components/patient-flow/sankey-chart.tsx`
- Create: `frontend/src/components/patient-flow/bottleneck-list.tsx`
- Create: `frontend/src/components/patient-flow/cohort-filter.tsx`

**Interfaces:**
- Consumes: `fetchSankeyFlow`, `fetchBottlenecks`, `fetchCohort` and their types (Task 6)
- Produces: the rendered `/patient-flow` page.

- [ ] **Step 1: Write `frontend/src/components/patient-flow/sankey-chart.tsx`**

```tsx
"use client";

import ReactECharts from "echarts-for-react";

import type { SankeyRow } from "@/lib/analytics-api";

export function SankeyChart({ data }: { data: SankeyRow[] }) {
  const nodeNames = new Set<string>();
  const links: { source: string; target: string; value: number }[] = [];

  for (const row of data) {
    const arrival = row.arrival_mode ?? "unknown arrival";
    const triage = row.triage_category ?? "unknown triage";
    const disposition = row.disposition ?? "unknown disposition";

    nodeNames.add(arrival);
    nodeNames.add(triage);
    nodeNames.add(disposition);

    links.push({ source: arrival, target: triage, value: row.count });
    links.push({ source: triage, target: disposition, value: row.count });
  }

  const option = {
    series: [
      {
        type: "sankey",
        data: Array.from(nodeNames).map((name) => ({ name })),
        links,
        emphasis: { focus: "adjacency" },
      },
    ],
    tooltip: { trigger: "item" },
  };

  return <ReactECharts option={option} style={{ height: 400 }} />;
}
```

- [ ] **Step 2: Write `frontend/src/components/patient-flow/bottleneck-list.tsx`**

```tsx
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

import type { BottleneckRow } from "@/lib/analytics-api";

export function BottleneckList({ data }: { data: BottleneckRow[] }) {
  if (data.length === 0) {
    return <p className="text-sm text-muted-foreground">No bottlenecks detected — all cohorts within 1.5x the overall median.</p>;
  }

  return (
    <div className="flex flex-col gap-3">
      {data.map((row) => (
        <Card key={`${row.patient_type}-${row.metric}`}>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">
              {row.patient_type} — {row.metric.replace(/_/g, " ")}
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted-foreground">
              {row.cohort_avg.toFixed(1)} avg vs. {row.overall_median.toFixed(1)} overall median —{" "}
              <strong>{row.ratio.toFixed(1)}x</strong>
            </p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
```

- [ ] **Step 3: Write `frontend/src/components/patient-flow/cohort-filter.tsx`**

```tsx
"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { CohortResponse } from "@/lib/analytics-api";

export function CohortFilter() {
  const [patientType, setPatientType] = useState("");
  const [triageCategory, setTriageCategory] = useState("");
  const [result, setResult] = useState<CohortResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  async function handleFilter() {
    setIsLoading(true);
    try {
      const params = new URLSearchParams();
      if (patientType) params.set("patient_type", patientType);
      if (triageCategory) params.set("triage_category", triageCategory);

      const response = await fetch(`/api/patient-flow/cohorts?${params.toString()}`);
      if (response.ok) {
        setResult(await response.json());
      }
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex gap-3">
        <div className="flex flex-col gap-1">
          <Label htmlFor="patient-type">Patient Type</Label>
          <Input id="patient-type" value={patientType} onChange={(e) => setPatientType(e.target.value)} placeholder="e.g. pediatric" />
        </div>
        <div className="flex flex-col gap-1">
          <Label htmlFor="triage-category">Triage Category</Label>
          <Input id="triage-category" value={triageCategory} onChange={(e) => setTriageCategory(e.target.value)} placeholder="e.g. urgent" />
        </div>
        <Button onClick={handleFilter} disabled={isLoading} className="self-end">
          {isLoading ? "Loading..." : "Filter"}
        </Button>
      </div>
      {result && (
        <div className="rounded-md border p-4 text-sm">
          <p>{result.filtered_count} encounters match</p>
          {result.avg_wait_minutes !== null && <p>Avg wait: {result.avg_wait_minutes.toFixed(1)} min</p>}
          {result.avg_los_hours !== null && <p>Avg LOS: {result.avg_los_hours.toFixed(1)} hrs</p>}
          {result.avg_satisfaction && <p>Most common satisfaction: {result.avg_satisfaction}</p>}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 4: Add a server-side proxy Route Handler for the cohort filter** (the `CohortFilter` component above is a Client Component and cannot read the httpOnly cookie directly, matching the same pattern Phase 1 established for `/api/me`)

Create `frontend/src/app/api/patient-flow/cohorts/route.ts`:
```typescript
import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function GET(request: NextRequest) {
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;

  if (!accessToken) {
    return NextResponse.json({ detail: "Not authenticated" }, { status: 401 });
  }

  const backendResponse = await fetch(
    `${API_BASE_URL}/api/v1/patient-flow/cohorts?${request.nextUrl.searchParams.toString()}`,
    { headers: { Authorization: `Bearer ${accessToken}` } },
  );

  const body = await backendResponse.json();
  return NextResponse.json(body, { status: backendResponse.status });
}
```

- [ ] **Step 5: Write `frontend/src/app/patient-flow/page.tsx`**

```tsx
import { redirect } from "next/navigation";

import { SankeyChart } from "@/components/patient-flow/sankey-chart";
import { BottleneckList } from "@/components/patient-flow/bottleneck-list";
import { CohortFilter } from "@/components/patient-flow/cohort-filter";
import { fetchBottlenecks, fetchSankeyFlow } from "@/lib/analytics-api";

async function getCurrentUser() {
  const { cookies } = await import("next/headers");
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;
  if (!accessToken) return null;

  const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    cache: "no-store",
  });

  if (!response.ok) return null;
  return response.json();
}

export default async function PatientFlowPage() {
  const user = await getCurrentUser();
  if (!user) {
    redirect("/login");
  }

  const [sankeyData, bottlenecks] = await Promise.all([fetchSankeyFlow(), fetchBottlenecks()]);

  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold">Patient Flow Analytics</h1>
      <p className="mt-2 text-sm text-muted-foreground">
        Flow tracked as Arrival Mode → Triage Category → Disposition (simplified from the full
        multi-stage pipeline — richer stage data isn&apos;t available in the current data source).
      </p>

      <div className="mt-6">
        <h2 className="mb-2 text-lg font-semibold">Patient Flow</h2>
        {sankeyData && sankeyData.length > 0 ? <SankeyChart data={sankeyData} /> : <p className="text-sm text-muted-foreground">No data available</p>}
      </div>

      <div className="mt-6">
        <h2 className="mb-2 text-lg font-semibold">Bottlenecks by Patient Type</h2>
        <BottleneckList data={bottlenecks ?? []} />
      </div>

      <div className="mt-6">
        <h2 className="mb-2 text-lg font-semibold">Cohort Explorer</h2>
        <CohortFilter />
      </div>
    </div>
  );
}
```

- [ ] **Step 6: Verify TypeScript compiles and the app builds**

```bash
cd frontend
pnpm exec tsc --noEmit
pnpm build
```

Expected: both succeed with no errors.

- [ ] **Step 7: Manual verification**

```bash
cd /Users/main/Documents/PulseIQ/backend && export PATH="$HOME/.local/bin:$PATH" && uv run uvicorn app.main:app --reload --port 8000 &
cd /Users/main/Documents/PulseIQ/frontend && pnpm dev &
sleep 3
curl -s -c /tmp/pulseiq_cookies.txt -X POST http://localhost:3000/api/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@pulseiq.dev", "password": "changeme123"}'
curl -s -b /tmp/pulseiq_cookies.txt http://localhost:3000/patient-flow | grep -o "Patient Flow Analytics"
```

Expected: `Patient Flow Analytics` printed. Stop background processes afterward.

- [ ] **Step 8: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add frontend/src/app/patient-flow frontend/src/components/patient-flow frontend/src/app/api/patient-flow
git commit -m "feat: build Module 2 patient flow page with sankey, bottlenecks, and cohort filter"
```

---

## Self-Review Notes

**Spec coverage:** Every section of the design doc maps to a task — data model (Task 1), import strategy (Task 2), KPI/chart mapping (Tasks 3, 5, 7), patient-flow Sankey/bottlenecks/cohorts (Tasks 4, 5, 8), backend architecture and API endpoints (Task 5), frontend (Tasks 6, 7, 8). The corrected "time-pattern" chart meaning (triage-category grouping instead of the design doc's originally assumed day/time fields, which don't actually exist in the confirmed dataset schema) is called out explicitly in Task 3 rather than silently diverging from the design doc.

**Placeholder scan:** No TBD/TODO markers; every step has complete, runnable code or exact commands.

**Type consistency:** `DashboardKPIs`, `TimePatternRow`, `PatientTypeRadarRow`, `WaitTimeDistributionRow`, `SankeyRow`, `BottleneckRow`, `CohortResponse` are defined once in Task 5 (backend Pydantic schemas) and mirrored exactly in Task 6 (frontend TypeScript interfaces) and consumed identically by Tasks 7-8's components. `Encounter`/`Patient` column names introduced in Task 1 are used identically by every subsequent task's queries — no renaming drift.
