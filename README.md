# PulseIQ

AI-powered hospital decision intelligence platform.

## Local development setup

1. Copy env file: `cp .env.example .env`
2. Start Postgres + Redis: `docker compose up -d`
3. Backend: see `backend/README.md`
4. Frontend: see `frontend/README.md`

## Phase 2: Dashboard & Patient Flow Analytics

To see real data on the new pages, import the dataset first (from `backend/`, after migrations are applied):

```
uv run python -m app.services.dataset_import
```

This downloads ~20,000 rows from two HuggingFace datasets, requires network access, and is idempotent (safe to re-run).

New pages:
- `/dashboard` — Module 1: real KPIs and charts
- `/patient-flow` — Module 2: Sankey flow, bottleneck detection, cohort filtering

Phase 2 design: `docs/superpowers/specs/2026-07-30-phase2-dashboard-patient-flow-design.md`

Full requirements: `docs/superpowers/specs/2026-07-29-pulseiq-srs-prd-design.md`
Phase 1 design: `docs/superpowers/specs/2026-07-29-phase1-foundation-design.md`
