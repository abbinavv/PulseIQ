# PulseIQ Backend

## Prerequisites

- Docker running (Postgres + Redis via `docker compose up -d` from the repo root)
- [uv](https://docs.astral.sh/uv/) installed
- **On macOS only:** LightGBM requires the OpenMP runtime, which isn't bundled. Install it before `uv sync` / before running `model_training.py`:

  ```
  brew install libomp
  ```

  Without this, `import lightgbm` (used by `app/services/model_training.py`) fails with `OSError: ... Library not loaded: @rpath/libomp.dylib`.

## Setup

1. Copy the env file:

   ```
   cp .env.example .env
   ```

2. Install dependencies:

   ```
   uv sync
   ```

3. Apply migrations:

   ```
   uv run alembic upgrade head
   ```

4. Seed the admin user:

   ```
   uv run python -m app.db.seed
   ```

   This seeds `admin@pulseiq.dev` / `changeme123`.

5. Start the dev server:

   ```
   uv run uvicorn app.main:app --reload --port 8000
   ```

   The API is now available at http://localhost:8000.

## Running tests

```
uv run pytest -v
```

Docker must be running — the test suite uses Testcontainers to spin up a real Postgres instance for each test module.

## Training and promoting predictive models

Once R2 credentials are provisioned:

1. Fill in `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME` in `.env`.
2. From `backend/`, run:

   ```
   uv run python -m app.services.model_training
   ```

   This trains both models, uploads the artifacts to R2, and registers both as `DEVELOPMENT` status.
3. Note the `model_id`s printed by the script.
4. Promote each to production (requires an `operations_manager` or `system_admin` authenticated user):

   ```
   curl -X POST http://localhost:8000/api/v1/models/{model_id}/promote \
     -H "Authorization: Bearer <token>"
   ```

   If you didn't capture the `model_id`s from the training script's output, list them via `GET /api/v1/models`.
5. Once both are promoted, `/predictions/length-of-stay` and `/predictions/icu-transfer` will return real predictions instead of 404.
