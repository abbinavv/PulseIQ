# Phase 2: Dashboard & Patient Flow Analytics — Design

**Date:** 2026-07-30
**Status:** Approved
**Parent spec:** [2026-07-29-pulseiq-srs-prd-design.md](./2026-07-29-pulseiq-srs-prd-design.md) (Section 9, Phase 2; Section 3, Modules 1-2)
**Branch:** `phase-2-dashboard-patient-flow`

## Purpose

Build Module 1 (Hospital Operations Dashboard) and Module 2 (Patient Flow Analytics) on top of Phase 1's foundation (auth, DB skeleton, Next.js/FastAPI shell). Unlike the SRS's original assumption of a live FHIR/ADT feed, this phase has no real EHR integration yet — that was never actually scheduled as its own phase in the SRS roadmap, just an ambient assumption behind Modules 1-2. Phase 2 therefore first establishes a real (not synthetic-from-scratch, not fabricated) data foundation, then builds the dashboard and flow analytics honestly on top of what that data actually supports.

## Data Source Decision

After evaluating multiple candidates (Kaggle's `prasad22/healthcare-dataset`, Kaggle's `jaderz/hospital-beds-management`, MIMIC-IV via PhysioNet, and a broad HuggingFace search), Phase 2 uses two complementary datasets from the same publisher, both real, freely downloadable, and CC-BY-4.0 licensed:

- **`electricsheepafrica/africa-synth-health-system-emergency-department-overcrowding-all`** (10,000 rows) — wait times (`wait_triage_min`, `wait_doctor_min`), length of stay (`ed_los_hrs`), boarding (`boarding_hrs`), left-without-being-seen, doctor/nurse-to-patient ratios, patient satisfaction, overcrowding flag.
- **`electricsheepafrica/africa-synth-health-system-emergency-triage-systems-all`** (~30,000 rows) — triage accuracy/quality metrics (`triage_accuracy`, `tews_score`, `gcs`), and critically, `patient_type` (pediatric/trauma/medical/surgical/obstetric) as a real cohort dimension.

**Rejected alternatives and why:**
- `prasad22/healthcare-dataset` — has admission/discharge dates and diagnosis, but no department field, no wait-time field, no satisfaction score. Would have required fabricating department assignment and satisfaction scores from an unrelated dataset (`jaderz/hospital-beds-management`), which conflicts with the project's "everything shown should be real" principle established in Phase 1.
- `jaderz/hospital-beds-management` (Kaggle) — plausible fit per secondary-source descriptions, but Kaggle's dataset pages are JS-rendered and inaccessible to automated fetching; exact columns could not be verified without manual download, and the HuggingFace-hosted alternative above proved to be a stronger, independently verifiable fit.
- MIMIC-IV — the real gold standard (genuine ICU/ED throughput data), but requires PhysioNet credentialing (a training course plus a signed data use agreement) — too large a prerequisite for this phase; worth revisiting when a phase specifically justifies that investment.

**Honest limitation carried through this entire design:** neither dataset has absolute admission dates or a true multi-department structure (departments like "Medical Ward," "ICU," "Surgical Ward" as physically distinct units with their own bed capacity). Both are ED-scoped. Every section below states plainly which SRS-specified feature this affects and how it's handled — by omission, not fabrication.

## Data Model

```sql
CREATE TABLE patients (
    patient_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    age INT,
    gender TEXT,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE encounters (
    encounter_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID REFERENCES patients(patient_id),
    source_dataset TEXT NOT NULL,          -- 'ed_overcrowding' | 'triage_systems'
    patient_type TEXT,                     -- pediatric/trauma/medical/surgical/obstetric (triage_systems only)
    arrival_mode TEXT,                     -- walk-in/ambulance/private_vehicle/referred (ed_overcrowding only)
    triage_category TEXT,
    wait_triage_minutes INT,
    wait_doctor_minutes INT,
    length_of_stay_hours NUMERIC,
    boarding_hours NUMERIC,                -- ed_overcrowding only
    left_without_being_seen BOOLEAN,       -- ed_overcrowding only
    doctor_patient_ratio NUMERIC,          -- ed_overcrowding only
    nurse_patient_ratio NUMERIC,           -- ed_overcrowding only
    satisfaction_rating TEXT,              -- ed_overcrowding only
    disposition TEXT,
    year INT,                              -- both sources only have year, no absolute date
    created_at TIMESTAMPTZ DEFAULT now(),

    CONSTRAINT chk_source_dataset CHECK (source_dataset IN ('ed_overcrowding', 'triage_systems'))
);

CREATE INDEX ix_encounters_patient_type ON encounters(patient_type);
CREATE INDEX ix_encounters_source_dataset ON encounters(source_dataset);
```

The existing `departments` table from Phase 1 is left in place but unused by Phase 2 — no encounter references it, since neither data source has real department data. It becomes relevant again once a genuinely multi-department data source exists.

## Import Strategy

`backend/app/services/dataset_import.py` — a one-time, idempotent import script (parallel to Phase 1's `app/db/seed.py` pattern):

1. Uses HuggingFace's official `datasets` Python library (new dependency) to load both datasets directly by name — no manual file download or staging required, unlike the Kaggle path originally considered.
2. Cleans each source independently:
   - Drops rows with missing/invalid critical fields (negative wait times, missing disposition)
   - Deduplicates exact-duplicate rows
   - Maps each source's columns onto the shared `encounters` schema (see mapping table below)
3. Creates one synthetic `patients` row per encounter (age/gender only — these datasets have no cross-visit patient identity, so no patient is ever linked across multiple encounters; this rules out any real 30-day-readmission computation, consistent with the KPI omission below)
4. Checks `encounters.source_dataset` counts before importing — skips re-import if data already present, so running the script twice is a no-op, matching Phase 1's seed script convention

**Column mapping (ed_overcrowding → encounters):**
`wait_triage_min`→`wait_triage_minutes`, `wait_doctor_min`→`wait_doctor_minutes`, `ed_los_hrs`→`length_of_stay_hours`, `boarding_hrs`→`boarding_hours`, `left_without_being_seen`→`left_without_being_seen`, `doctor_patient_ratio`→`doctor_patient_ratio`, `nurse_patient_ratio`→`nurse_patient_ratio`, `patient_satisfaction`→`satisfaction_rating`, `arrival_mode`→`arrival_mode`, `triage_category`→`triage_category`, `disposition`→`disposition`, `year`→`year`, `age`→`patients.age`, `sex`→`patients.gender`.

**Column mapping (triage_systems → encounters):**
`time_to_triage_min`→`wait_triage_minutes`, `actual_wait_min`→`wait_doctor_minutes`, `los_hours`→`length_of_stay_hours`, `patient_type`→`patient_type`, `assigned_category`→`triage_category`, `disposition`→`disposition`, `year`→`year`, `age`→`patients.age`, `sex`→`patients.gender`. Fields with no equivalent in this source (`boarding_hours`, `left_without_being_seen`, ratios, `satisfaction_rating`, `arrival_mode`) are left `NULL`.

## KPI & Chart Mapping

**Dashboard KPI cards — computed from real data:**

| KPI | Source(s) | Computation |
|---|---|---|
| Average Wait Time (Triage) | Both | `AVG(wait_triage_minutes)` |
| Average Wait Time (Doctor) | Both | `AVG(wait_doctor_minutes)` |
| Average Length of Stay | Both | `AVG(length_of_stay_hours)` |
| Average Boarding Time | `ed_overcrowding` only | `AVG(boarding_hours) WHERE source_dataset = 'ed_overcrowding'` |
| Left Without Being Seen Rate | `ed_overcrowding` only | `COUNT(*) FILTER (WHERE left_without_being_seen) / COUNT(*)` |
| Doctor Utilization (ratio) | `ed_overcrowding` only | `AVG(doctor_patient_ratio)` |
| Encounters by Patient Type | `triage_systems` only | `COUNT(*) GROUP BY patient_type` |

**KPIs explicitly omitted (shown as "Requires richer data source," never fabricated):** Bed Occupancy Rate, ICU Occupancy Rate, 30-Day Readmission Rate. None are computable — no bed capacity denominator exists in either source, and no patient is trackable across multiple visits.

**Charts:**

| SRS Chart (Section 3, Module 1) | Phase 2 Treatment | Why |
|---|---|---|
| Admissions Trend | **Replaced** with "Encounters by Time of Day / Day of Week" | Neither source has absolute admission dates, only `year` — a real day-by-day trend line cannot be built without fabricating dates |
| Occupancy Heatmap | **Omitted entirely** | No bed capacity data in either source |
| Department Performance Radar | **Replaced** with "Patient Type Performance Radar" | No real department field exists; `patient_type` (pediatric/trauma/medical/surgical/obstetric) is the closest real cohort dimension available, and the radar's axes (wait time, LOS, satisfaction) still work meaningfully across it |
| Wait Time Distribution | **Built as specified** | Real data — histogram of `wait_triage_minutes`/`wait_doctor_minutes`, split by `triage_category` |
| Patient Flow Sankey | **Simplified to 3 stages**: Arrival Mode → Triage Category → Disposition | Per the earlier Option 1 decision: build only the stages the data supports rather than fabricating Ward/ICU transfer timestamps that don't exist in either source |

**Bottleneck detection (Module 2, FR-2.3):** Re-scoped from "per-department" to "per-`patient_type`" — same underlying logic (compare a cohort's dwell time/wait time against a rolling median across all encounters), applied to the real dimension available. E.g., "Surgical-type encounters have LOS 1.6× the overall median" is a real, honest signal from this data.

**Cohort analysis (FR-2.4):** Filter by `patient_type`, `triage_category`, `arrival_mode`, or `source_dataset` — all real, queryable dimensions.

## Backend Architecture

```
backend/app/
├── models/
│   ├── patient.py           # Patient ORM model
│   └── encounter.py         # Encounter ORM model
├── services/
│   ├── dataset_import.py    # Fetches both HF datasets, cleans, loads into DB (idempotent)
│   └── analytics_service.py # KPI/chart aggregation queries (plain SQL via SQLAlchemy, no caching layer per Approach A)
├── api/v1/
│   ├── dashboard.py         # KPI + chart endpoints
│   └── patient_flow.py      # Sankey, bottleneck, cohort endpoints
└── schemas/
    ├── dashboard.py         # Response schemas for dashboard endpoints
    └── patient_flow.py      # Response schemas for patient-flow endpoints
```

All new routes require authentication via the existing `Depends(get_current_user)` pattern from Phase 1 — no new auth work.

## API Endpoints

```
GET /api/v1/dashboard/kpis
  -> { avg_wait_triage_minutes, avg_wait_doctor_minutes, avg_length_of_stay_hours,
       avg_boarding_hours, lwbs_rate, avg_doctor_patient_ratio,
       encounters_by_patient_type: { pediatric: N, trauma: N, ... } }

GET /api/v1/dashboard/charts/time-pattern
  -> [{ day_of_week, time_of_day, encounter_count }, ...]

GET /api/v1/dashboard/charts/patient-type-radar
  -> [{ patient_type, avg_wait_minutes, avg_los_hours, avg_satisfaction }, ...]

GET /api/v1/dashboard/charts/wait-time-distribution
  -> [{ triage_category, bucket_min, bucket_max, count }, ...]

GET /api/v1/patient-flow/sankey
  -> [{ arrival_mode, triage_category, disposition, count }, ...]  (flow volumes for Sankey rendering)

GET /api/v1/patient-flow/bottlenecks
  -> [{ patient_type, metric: "los_hours" | "wait_minutes", cohort_avg, overall_median, ratio }, ...]
     (flagged where ratio > 1.5)

GET /api/v1/patient-flow/cohorts?patient_type=X&triage_category=Y&arrival_mode=Z
  -> { filtered_count, avg_wait_minutes, avg_los_hours, avg_satisfaction, encounters: [...] }
```

## Frontend

- `/dashboard` — replaces Phase 1's placeholder page with the real Module 1 dashboard: KPI cards + the 4 charts from the mapping table above
- `/patient-flow` — new page: Sankey diagram, bottleneck list, cohort filter panel (Module 2)
- Charting library: **Apache ECharts** via `echarts-for-react` (new frontend dependency) — chosen over Plotly for stronger native Sankey diagram support, matching the SRS's Section 10.1 tech stack (which lists both Plotly and Apache ECharts as acceptable)

## Testing

- Backend: pytest tests for `analytics_service.py`'s aggregation functions using Testcontainers with a small fixture dataset (not the full 40k-row import — a handful of representative rows covering both source datasets), verifying KPI math and bottleneck-ratio calculation
- Import script: a test verifying idempotency (running twice produces no duplicate rows) and column-mapping correctness (spot-check a few known fields land in the right columns)
- Frontend: component-level rendering tests for the KPI cards and charts using mock API responses; no E2E yet for this phase (matches Phase 1's incremental approach to test tooling)

## Out of Scope for Phase 2

FHIR/ADT ingestion, real multi-department structure, absolute-date admissions trend, bed/ICU occupancy, 30-day readmission tracking, any predictive models (Module 3), optimization (Module 4), AI assistant (Module 5+). These remain either genuinely deferred to a later phase (when a richer data source exists) or explicitly out of the SRS's Phase 2 scope per Section 9's roadmap.
