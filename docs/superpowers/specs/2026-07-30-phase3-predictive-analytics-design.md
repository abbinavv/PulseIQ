# Phase 3: Predictive Analytics — Design

**Date:** 2026-07-30
**Status:** Approved
**Parent spec:** [2026-07-29-pulseiq-srs-prd-design.md](./2026-07-29-pulseiq-srs-prd-design.md) (Section 9, Phase 3; Section 3 Module 3; Section 4.5/7 Module 7; Section 7.1)
**Branch:** `phase-3-predictive-analytics`

## Purpose

Build Module 3 (Predictive Analytics) and Module 7 (Explainable AI) on top of Phase 2's real ED dataset (`patients`/`encounters`, ~20,000 rows from `ed_overcrowding` and `triage_systems`). Following the same honesty principle established in Phase 2's design: build only the models our actual data can genuinely support, explicitly omit or reframe anything that would require fabricated data, and document every substitution rather than silently diverging from the SRS.

## Model Scope Decision

The SRS specifies 5 predictive capabilities under Module 3 (FR-3.1 through FR-3.4). Each was assessed against the real `encounters` schema (Phase 2):

| SRS Model | Requires | Available? | Decision |
|---|---|---|---|
| FR-3.1 Admission Forecast | Time-series over real calendar dates | Only `year` (int) exists — no date/timestamp field at all | **Not built.** No time axis to forecast along. |
| FR-3.2 Bed Occupancy Prediction | Bed capacity per department + admission/discharge timestamps | No bed capacity, no department structure, no absolute dates | **Not built.** The core input (capacity) doesn't exist in either source dataset. |
| FR-3.3 Length of Stay Prediction | Demographics, diagnosis/acuity, admission features → LOS | `age`, `gender`, `patient_type`, `triage_category`, `arrival_mode`, `wait_*`, and the real target `length_of_stay_hours` are all present | **Built.** A real, honest regression problem on data we already have. |
| FR-3.4a Readmission Risk (30-day) | Same patient linked across multiple visits | No cross-visit patient identity — each row is an independent synthetic encounter | **Not built.** Cannot detect "the same patient came back" with this data. |
| FR-3.4b ICU Transfer Risk | Vitals trajectory, MEWS score, serial measurements, "unplanned" transfer signal | No vitals trajectory or serial measurements — one snapshot per encounter. `disposition` does include an ICU-related outcome value. | **Built, reframed.** See below. |

**Explicit reframing of FR-3.4b:** the SRS's original design predicts an *unplanned* ICU transfer during an admission, using a vitals trajectory. Our data cannot support that. Instead, Phase 3 builds a classifier predicting **ICU as the intake-time disposition outcome** — a different, more limited question than the SRS intended, using only information available at/near arrival. This is a deliberate, documented substitute, not a silent scope-narrowing.

**Result:** Phase 3 builds exactly 2 models — LOS regression and ICU-transfer-at-intake classification — both explained via SHAP (Module 7). Admission forecasting, bed occupancy prediction, and readmission risk remain undone until a data source with real dates, capacity figures, or patient-linkage exists.

## Model 1: Length of Stay (LOS) Regression

| Parameter | Value |
|---|---|
| Target | `length_of_stay_hours` |
| Features | `age`, `gender`, `patient_type`, `triage_category`, `arrival_mode`, `wait_triage_minutes`, `wait_doctor_minutes`, `source_dataset` |
| Algorithm | LightGBM Regressor |
| Train/test split | 80/20, stratified by `source_dataset` (keeps both source populations represented in both splits, given their differing LOS distributions found during Phase 2's final review) |
| Evaluation metrics | R², MAE |
| Categorical handling | LightGBM native categorical support (no one-hot encoding needed) |

**Note on `source_dataset` as a feature:** Phase 2's final review found the two source datasets have structurally different LOS/wait-time distributions (2x+ difference). Rather than blending them silently, including `source_dataset` as an explicit categorical feature lets the model learn this difference directly — more honest than hiding it, and it becomes a legitimate top SHAP feature if the source genuinely drives the prediction.

## Model 2: ICU Transfer Classification

| Parameter | Value |
|---|---|
| Target | Binary: `disposition` indicates ICU (exact value confirmed against real data during implementation, not assumed) |
| Features | `age`, `gender`, `patient_type`, `triage_category`, `arrival_mode`, `wait_triage_minutes`, `wait_doctor_minutes`, `source_dataset` (same as Model 1, minus `length_of_stay_hours` — including it would leak outcome-adjacent information, since LOS and disposition are determined together) |
| Algorithm | LightGBM Classifier |
| Class imbalance handling | `class_weight='balanced'` (ICU transfers are expected to be a minority class) |
| Evaluation metrics | AUROC, precision, recall, confusion matrix |

## Model Registry (SRS Section 7.1, scoped to Phase 3's needs)

```sql
CREATE TABLE model_registry (
    model_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_name TEXT NOT NULL,              -- 'los_prediction_lightgbm' | 'icu_transfer_lightgbm'
    model_type TEXT NOT NULL,              -- 'REGRESSION' | 'CLASSIFICATION'
    algorithm TEXT NOT NULL,               -- 'LightGBM'
    version TEXT NOT NULL,                 -- semantic version, e.g. '1.0.0'
    status TEXT NOT NULL DEFAULT 'DEVELOPMENT',  -- DEVELOPMENT | STAGING | PRODUCTION | DEPRECATED | RETIRED
    training_dataset_hash TEXT,
    training_row_count INT,
    hyperparameters JSONB,
    metrics JSONB,                          -- {"r2": 0.72, "mae": 1.3} or {"auroc": 0.81, "precision": ..., "recall": ...}
    artifact_path TEXT NOT NULL,            -- object key in R2 bucket
    shap_baseline JSONB,                    -- precomputed SHAP expected_value(s)
    created_at TIMESTAMPTZ DEFAULT now(),
    promoted_at TIMESTAMPTZ,
    promoted_by UUID REFERENCES users(user_id),

    CONSTRAINT chk_model_type CHECK (model_type IN ('REGRESSION', 'CLASSIFICATION')),
    CONSTRAINT chk_status CHECK (status IN ('DEVELOPMENT', 'STAGING', 'PRODUCTION', 'DEPRECATED', 'RETIRED'))
);
```

**Lifecycle (scoped down from the SRS's full A/B-testing workflow — meaningless with 2 models and no live traffic yet):**
- Training script inserts a row with `status='DEVELOPMENT'`
- `POST /api/v1/models/{id}/promote` (requires `operations_manager` or `system_admin` role, per the existing Phase 1 RBAC pattern) moves it to `'PRODUCTION'`
- Only one `'PRODUCTION'` row per `model_name` at a time in Phase 3. Promoting a new version auto-transitions the prior production row for that `model_name` to `'DEPRECATED'` (never deleted — matches the SRS's audit-retention intent)
- Inference always loads whichever row has `status='PRODUCTION'` for the requested `model_name`

**Artifact storage — Cloudflare R2:**
- `backend/app/services/model_storage.py` wraps `boto3`'s S3 client pointed at R2's S3-compatible endpoint
- Config via env vars: `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME` — added to `backend/.env.example` as placeholders with a comment that they must be filled in with real Cloudflare R2 credentials before the training script can run (the user will create the R2 bucket and API token manually; this is an account-level action outside the scope of automated implementation)
- Training/serving code fails with a clear, actionable error if these env vars are unset — never silently skips upload or falls back to local-only storage without saying so

## SHAP Integration (Module 7)

`backend/app/services/explanation_service.py`:
- Given a trained model (loaded from R2) and a single input feature row, returns:
```json
{
  "prediction": { "value": 6.2, "model_version": "1.0.0" },
  "explanation": {
    "method": "SHAP (TreeExplainer)",
    "base_value": 3.1,
    "top_features": [
      {"feature": "patient_type", "value": "surgical", "shap_value": 1.8, "direction": "increases"},
      {"feature": "age", "value": 74, "shap_value": 0.9, "direction": "increases"}
    ]
  }
}
```
- Uses `shap.TreeExplainer` — exact (not approximated) for LightGBM tree models, and fast enough for real-time per-request inference at this data scale
- Top 5 features by absolute SHAP value returned (matches the SRS's FR-7.1 example pattern of surfacing the most impactful factors, not every feature)
- `shap_baseline` (the explainer's expected value) is precomputed once at training time and stored in the registry row, avoiding recomputation on every inference request

## Training Pipeline

`backend/app/services/model_training.py` (run manually, following Phase 2's `dataset_import.py` script pattern — `uv run python -m app.services.model_training`):

```
Load encounters from DB
  → engineer features (shared feature engineering for both models)
  → 80/20 train/test split, stratified by source_dataset
  → train LightGBM (regressor for LOS, classifier for ICU-transfer)
  → evaluate on holdout (R²/MAE or AUROC/precision/recall)
  → compute SHAP TreeExplainer baseline
  → serialize model + feature-engineering config together (joblib)
  → upload artifact to R2, get object key
  → insert model_registry row (status=DEVELOPMENT) with metrics + artifact_path + shap_baseline
  → print evaluation summary and a reminder that promotion requires calling POST /api/v1/models/{id}/promote
```

Both models are trained in one script run (sharing the same feature-loading/engineering step), producing two registry rows.

**Feature engineering consistency:** the exact preprocessing/encoding logic used at training time is serialized alongside the model (not reimplemented separately at inference time), so inference can never silently drift from what the model was actually trained on.

## API Endpoints

```
POST /api/v1/predictions/los
  body: { age, gender, patient_type, triage_category, arrival_mode,
          wait_triage_minutes, wait_doctor_minutes, source_dataset }
  -> { prediction: { value_hours, model_version }, explanation: {...} }

POST /api/v1/predictions/icu-transfer
  body: (same shape)
  -> { prediction: { probability, predicted_class, model_version }, explanation: {...} }

GET /api/v1/models
  -> list of all model_registry entries (feeds the model performance view, FR-7.4)

POST /api/v1/models/{id}/promote
  -> promotes a DEVELOPMENT/STAGING model to PRODUCTION, deprecates the prior PRODUCTION row
     for the same model_name. Requires operations_manager or system_admin role.
```

All routes require authentication via the existing Phase 1 `Depends(get_current_user)` pattern. The promote endpoint additionally requires the existing `require_role(...)` dependency.

## Frontend

Two separate pages (not a combined form), per explicit decision:

- `/predictions/length-of-stay` — a form matching Model 1's input fields, submitting to `/api/v1/predictions/los`, rendering the predicted LOS plus a SHAP horizontal-bar breakdown (reusing ECharts, consistent with Phase 2's charting choice)
- `/predictions/icu-transfer` — a form matching Model 2's input fields, submitting to `/api/v1/predictions/icu-transfer`, rendering the predicted probability/class plus its SHAP breakdown

Both pages follow the existing protected-route pattern (`getCurrentUser()` server-side auth check, redirect to `/login` if absent) established in Phase 2's `/dashboard` and `/patient-flow` pages. Navigation links to both new pages are added to the dashboard header, alongside the existing `/patient-flow` link (Phase 2's final review flagged that an unlinked page is effectively invisible — this phase applies that lesson from the start rather than needing a fix-round).

## Testing

- Backend: pytest tests for `explanation_service.py` (SHAP contributions sum to `prediction - base_value` within tolerance, matching the consistency check the SRS's Section 8.2 specifies), `model_training.py`'s feature engineering functions (pure functions, testable without a full training run), and the prediction/promote API routes using Testcontainers (matching the established project pattern) with a small pre-populated `model_registry` fixture row rather than requiring a full model training run in CI
- The full training pipeline (actual LightGBM training + R2 upload) is run manually during implementation, not as an automated test — training real models is a data-science verification step, not a unit-testable assertion
- Frontend: component tests for the two prediction pages using mocked API responses, consistent with Phase 1/2's incremental testing approach

## Out of Scope for Phase 3

Admission forecasting, bed occupancy prediction, 30-day readmission risk (all blocked by missing data as documented above), Prophet/LSTM time-series models, the SRS's full multi-version A/B-testing promotion workflow, real-time model retraining/drift detection (Section 7.1's "Monitoring → Retraining" loop), Module 4 (Resource Optimization), Module 5+ (AI Assistant and beyond). A real Cloudflare R2 bucket and API credentials must be provisioned manually before the training script can be run to completion — this is documented as a required manual setup step, not automated.

## Open Question Carried Forward

The exact `disposition` value indicating ICU (e.g. `"icu"`, `"admitted_icu"`, or similar) will be confirmed against the real imported data during implementation rather than assumed in this design — if no clear ICU-indicating disposition value exists in the actual data, this will be surfaced immediately as a blocker requiring a design revision, not silently worked around.
