# PulseIQ Backend

## Prerequisites

- Docker running (Postgres + Redis via `docker compose up -d` from the repo root)
- [uv](https://docs.astral.sh/uv/) installed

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
