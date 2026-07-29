# Phase 1: Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up a working PulseIQ repo — Next.js frontend, FastAPI backend, PostgreSQL (TimescaleDB+pgvector) database, Redis — with a real JWT-based login/refresh/logout flow and one protected placeholder dashboard page proving the auth round-trip end to end.

**Architecture:** A single git repo with plain `/frontend` and `/backend` sibling directories (no monorepo tool). Docker Compose runs only Postgres and Redis; FastAPI (via `uv run uvicorn --reload`) and Next.js (via `pnpm dev`) run natively on the host for fast hot-reload. The backend exposes versioned REST endpoints under `/api/v1`; the frontend calls them through a typed fetch wrapper and stores the JWT in an httpOnly cookie.

**Tech Stack:** FastAPI, SQLAlchemy 2.0, Alembic, uv, PostgreSQL 16 + TimescaleDB + pgvector, Redis, pytest, Testcontainers, Next.js (App Router), TypeScript, Tailwind CSS, pnpm.

## Global Constraints

- Access JWT expiry: exactly 15 minutes. Refresh JWT expiry: exactly 24 hours, rotated on every use.
- Passwords hashed with bcrypt — never store or log plaintext passwords.
- JWT stored in an httpOnly cookie on the frontend, never `localStorage`.
- All API routes live under `/api/v1/...`.
- `user_role` enum values, verbatim: `system_admin`, `operations_manager`, `department_head`, `ed_manager`, `data_analyst`, `auditor`.
- Table/column names must match the Phase 1 design doc exactly: `departments(department_id, name, type, created_at)`, `users(user_id, email, hashed_password, full_name, role, department_id, is_active, created_at)`, `audit_logs(log_id, user_id, action, resource_type, resource_id, ip_address, details, created_at)`.
- No ML models, FHIR/ADT ingestion, Celery/Redis background jobs, RAG/LLM, WebSocket updates, Keycloak/OIDC, or Kubernetes config in this phase.
- Backend tests use Testcontainers against a real ephemeral Postgres — no mocked DB layer.
- Every commit message is a plain, imperative one-liner (no co-author trailer needed for this internal plan unless the executing tool adds one automatically).

---

## Task 1: Repo Scaffold & Docker Compose

**Files:**
- Create: `/Users/main/Documents/PulseIQ/.gitignore`
- Create: `/Users/main/Documents/PulseIQ/README.md`
- Create: `/Users/main/Documents/PulseIQ/docker-compose.yml`
- Create: `/Users/main/Documents/PulseIQ/.env.example`

**Interfaces:**
- Produces: a running `postgres` service on `localhost:5432` (db `pulseiq`, user `pulseiq`, password from `.env`) with TimescaleDB and pgvector extensions available to be created; a running `redis` service on `localhost:6379`. Later tasks depend on these ports and credentials.

- [ ] **Step 1: Initialize git repo**

```bash
cd /Users/main/Documents/PulseIQ && git init
```

Expected: `Initialized empty Git repository in /Users/main/Documents/PulseIQ/.git/`

- [ ] **Step 2: Write `.gitignore`**

```gitignore
# Python
__pycache__/
*.pyc
.venv/
.env
backend/.venv/

# Node
node_modules/
.next/
frontend/.env.local

# OS
.DS_Store

# Docker
postgres_data/
```

- [ ] **Step 3: Write `.env.example`**

```bash
# Postgres
POSTGRES_USER=pulseiq
POSTGRES_PASSWORD=pulseiq_dev_password
POSTGRES_DB=pulseiq
POSTGRES_PORT=5432

# Redis
REDIS_PORT=6379

# Backend
JWT_SECRET_KEY=dev-secret-change-in-production
DATABASE_URL=postgresql+psycopg://pulseiq:pulseiq_dev_password@localhost:5432/pulseiq
REDIS_URL=redis://localhost:6379/0
```

- [ ] **Step 4: Copy to real `.env`**

```bash
cp .env.example .env
```

- [ ] **Step 5: Write `docker-compose.yml`**

```yaml
services:
  postgres:
    image: timescale/timescaledb-ha:pg16
    restart: unless-stopped
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    ports:
      - "${POSTGRES_PORT}:5432"
    volumes:
      - postgres_data:/home/postgres/pgdata/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 5s
      timeout: 5s
      retries: 10

  redis:
    image: redis:7-alpine
    restart: unless-stopped
    ports:
      - "${REDIS_PORT}:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  postgres_data:
```

- [ ] **Step 6: Start services and verify health**

```bash
docker compose up -d
sleep 5
docker compose ps
```

Expected: both `postgres` and `redis` show `(healthy)` in the STATUS column.

- [ ] **Step 7: Enable pgvector extension in the running database**

```bash
docker compose exec postgres psql -U pulseiq -d pulseiq -c "CREATE EXTENSION IF NOT EXISTS vector; CREATE EXTENSION IF NOT EXISTS timescaledb;"
```

Expected: `CREATE EXTENSION` printed twice (or `NOTICE: extension "..." already exists, skipping` on rerun).

- [ ] **Step 8: Write `README.md`**

```markdown
# PulseIQ

AI-powered hospital decision intelligence platform.

## Local development setup

1. Copy env file: `cp .env.example .env`
2. Start Postgres + Redis: `docker compose up -d`
3. Backend: see `backend/README.md`
4. Frontend: see `frontend/README.md`

Full requirements: `docs/superpowers/specs/2026-07-29-pulseiq-srs-prd-design.md`
Phase 1 design: `docs/superpowers/specs/2026-07-29-phase1-foundation-design.md`
```

- [ ] **Step 9: Commit**

```bash
git add .gitignore README.md docker-compose.yml .env.example docs/
git commit -m "chore: scaffold repo with docker-compose for postgres and redis"
```

---

## Task 2: Backend Skeleton — FastAPI App, Config, DB Session

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/main.py`
- Create: `backend/app/core/__init__.py`
- Create: `backend/app/core/config.py`
- Create: `backend/app/db/__init__.py`
- Create: `backend/app/db/session.py`
- Create: `backend/app/db/base.py`
- Create: `backend/.env.example`
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/test_health.py`

**Interfaces:**
- Produces: `app.core.config.settings` (a `Settings` instance with `.database_url: str`, `.jwt_secret_key: str`, `.redis_url: str`); `app.db.session.get_db()` (a FastAPI dependency yielding a SQLAlchemy `Session`); `app.db.base.Base` (SQLAlchemy `DeclarativeBase` subclass all models inherit); a FastAPI `app` instance in `app.main` with a `GET /health` route returning `{"status": "ok"}`.

- [ ] **Step 1: Initialize uv project**

```bash
cd /Users/main/Documents/PulseIQ/backend
uv init --python 3.12 --no-readme --package
```

Expected: creates `pyproject.toml`, `backend/app/__init__.py` (if not present), `.python-version`.

- [ ] **Step 2: Add dependencies**

```bash
uv add fastapi "uvicorn[standard]" sqlalchemy alembic psycopg[binary] pydantic-settings "passlib[bcrypt]" "python-jose[cryptography]" python-multipart
uv add --dev pytest pytest-asyncio httpx testcontainers[postgres]
```

Expected: `pyproject.toml` now lists these under `[project] dependencies` and `[dependency-groups] dev`; `uv.lock` is created/updated.

- [ ] **Step 3: Write `backend/.env.example`**

```bash
DATABASE_URL=postgresql+psycopg://pulseiq:pulseiq_dev_password@localhost:5432/pulseiq
JWT_SECRET_KEY=dev-secret-change-in-production
REDIS_URL=redis://localhost:6379/0
```

```bash
cp .env.example .env
```

- [ ] **Step 4: Write the failing test for `/health`**

`backend/tests/test_health.py`:
```python
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 5: Run test to verify it fails**

```bash
uv run pytest tests/test_health.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.main'` (or similar, since `app/main.py` doesn't exist yet).

- [ ] **Step 6: Write `app/core/config.py`**

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret_key: str
    redis_url: str
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_hours: int = 24


settings = Settings()
```

- [ ] **Step 7: Write `app/db/base.py`**

```python
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
```

- [ ] **Step 8: Write `app/db/session.py`**

```python
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 9: Write `app/main.py`**

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="PulseIQ API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

- [ ] **Step 10: Run test to verify it passes**

```bash
uv run pytest tests/test_health.py -v
```

Expected: PASS — `1 passed`.

- [ ] **Step 11: Commit**

```bash
git add backend/pyproject.toml backend/uv.lock backend/.python-version backend/.env.example backend/app backend/tests
git commit -m "feat: add FastAPI backend skeleton with health check"
```

---

## Task 3: Database Models — Departments, Users, Audit Logs

**Files:**
- Create: `backend/app/models/__init__.py`
- Create: `backend/app/models/department.py`
- Create: `backend/app/models/user.py`
- Create: `backend/app/models/audit_log.py`
- Create: `backend/tests/test_models.py`

**Interfaces:**
- Consumes: `app.db.base.Base` (Task 2)
- Produces: `app.models.department.Department` (columns: `department_id: uuid.UUID`, `name: str`, `type: str`, `created_at: datetime`); `app.models.user.UserRole` (Python `enum.Enum` with members `SYSTEM_ADMIN="system_admin"`, `OPERATIONS_MANAGER="operations_manager"`, `DEPARTMENT_HEAD="department_head"`, `ED_MANAGER="ed_manager"`, `DATA_ANALYST="data_analyst"`, `AUDITOR="auditor"`); `app.models.user.User` (columns: `user_id: uuid.UUID`, `email: str`, `hashed_password: str`, `full_name: str`, `role: UserRole`, `department_id: uuid.UUID | None`, `is_active: bool`, `created_at: datetime`); `app.models.audit_log.AuditLog` (columns: `log_id: uuid.UUID`, `user_id: uuid.UUID | None`, `action: str`, `resource_type: str | None`, `resource_id: uuid.UUID | None`, `ip_address: str | None`, `details: dict | None`, `created_at: datetime`).

- [ ] **Step 1: Write the failing test for model definitions**

`backend/tests/test_models.py`:
```python
import uuid

from app.models.department import Department
from app.models.user import User, UserRole
from app.models.audit_log import AuditLog


def test_department_has_expected_columns():
    dept = Department(name="Emergency", type="ED")
    assert dept.name == "Emergency"
    assert dept.type == "ED"


def test_user_role_enum_values():
    assert UserRole.SYSTEM_ADMIN.value == "system_admin"
    assert UserRole.OPERATIONS_MANAGER.value == "operations_manager"
    assert UserRole.DEPARTMENT_HEAD.value == "department_head"
    assert UserRole.ED_MANAGER.value == "ed_manager"
    assert UserRole.DATA_ANALYST.value == "data_analyst"
    assert UserRole.AUDITOR.value == "auditor"


def test_user_has_expected_columns():
    user = User(
        email="ops@hospital.org",
        hashed_password="hashed",
        full_name="Ops Manager",
        role=UserRole.OPERATIONS_MANAGER,
        is_active=True,
    )
    assert user.email == "ops@hospital.org"
    assert user.role == UserRole.OPERATIONS_MANAGER


def test_audit_log_accepts_json_details():
    log = AuditLog(
        user_id=uuid.uuid4(),
        action="login",
        details={"ip": "127.0.0.1"},
    )
    assert log.action == "login"
    assert log.details == {"ip": "127.0.0.1"}
```

- [ ] **Step 2: Run test to verify it fails**

```bash
uv run pytest tests/test_models.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.models'`.

- [ ] **Step 3: Write `app/models/department.py`**

```python
import uuid
from datetime import datetime

from sqlalchemy import String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Department(Base):
    __tablename__ = "departments"

    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String, nullable=False)
    type: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
```

- [ ] **Step 4: Write `app/models/user.py`**

```python
import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, String, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class UserRole(str, enum.Enum):
    SYSTEM_ADMIN = "system_admin"
    OPERATIONS_MANAGER = "operations_manager"
    DEPARTMENT_HEAD = "department_head"
    ED_MANAGER = "ed_manager"
    DATA_ANALYST = "data_analyst"
    AUDITOR = "auditor"


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String, nullable=False)
    full_name: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole, name="user_role", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.department_id"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
```

- [ ] **Step 5: Write `app/models/audit_log.py`**

```python
import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AuditLog(Base):
    __tablename__ = "audit_logs"

    log_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=True
    )
    action: Mapped[str] = mapped_column(String, nullable=False)
    resource_type: Mapped[str | None] = mapped_column(String, nullable=True)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String, nullable=True)
    details: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
```

- [ ] **Step 6: Write `app/models/__init__.py`** (so Alembic autogenerate sees all models via `Base.metadata`)

```python
from app.models.audit_log import AuditLog
from app.models.department import Department
from app.models.user import User, UserRole

__all__ = ["AuditLog", "Department", "User", "UserRole"]
```

- [ ] **Step 7: Run test to verify it passes**

```bash
uv run pytest tests/test_models.py -v
```

Expected: PASS — `4 passed`.

- [ ] **Step 8: Commit**

```bash
git add backend/app/models backend/tests/test_models.py
git commit -m "feat: add Department, User, AuditLog SQLAlchemy models"
```

---

## Task 4: Alembic Migration for Phase 1 Schema

**Files:**
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`
- Create: `backend/alembic/script.py.mako`
- Create: `backend/alembic/versions/0001_initial_schema.py`
- Create: `backend/tests/test_migration.py`

**Interfaces:**
- Consumes: `app.db.base.Base` and `app.models` (Task 3), `app.core.config.settings` (Task 2)
- Produces: a runnable `alembic upgrade head` that creates the `user_role` enum type and the `departments`, `users`, `audit_logs` tables in Postgres, matching the design doc's SQL exactly.

- [ ] **Step 1: Initialize Alembic**

```bash
cd /Users/main/Documents/PulseIQ/backend
uv run alembic init alembic
```

Expected: creates `alembic.ini`, `alembic/env.py`, `alembic/script.py.mako`, `alembic/versions/`.

- [ ] **Step 2: Edit `alembic.ini`** — remove the hardcoded `sqlalchemy.url` line (it will be set programmatically in `env.py`)

Find this line and delete it:
```ini
sqlalchemy.url = driver://user:pass@localhost/dbname
```

- [ ] **Step 3: Edit `alembic/env.py`** to use `app.core.config.settings` and `app.db.base.Base`

Replace the `target_metadata = None` line and add config wiring. The full relevant section of `alembic/env.py` after edits:

```python
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.db.base import Base
import app.models  # noqa: F401  ensures all models are registered on Base.metadata

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

- [ ] **Step 4: Generate the initial migration via autogenerate**

```bash
uv run alembic revision --autogenerate -m "initial schema"
```

Expected: creates `alembic/versions/<hash>_initial_schema.py` containing `op.create_table` calls for `departments`, `users`, `audit_logs` and `op.execute`/enum creation for `user_role`.

- [ ] **Step 5: Rename the generated file for stable ordering**

```bash
mv alembic/versions/*_initial_schema.py alembic/versions/0001_initial_schema.py
```

- [ ] **Step 6: Manually review the generated file** — open `alembic/versions/0001_initial_schema.py` and verify column names/types match the design doc's SQL exactly (`department_id`, `name`, `type`, `created_at` on `departments`; `user_id`, `email`, `hashed_password`, `full_name`, `role`, `department_id`, `is_active`, `created_at` on `users`; `log_id`, `user_id`, `action`, `resource_type`, `resource_id`, `ip_address`, `details`, `created_at` on `audit_logs`). Fix any discrepancy directly in this file before proceeding.

- [ ] **Step 7: Write the migration smoke test**

`backend/tests/test_migration.py`:
```python
from sqlalchemy import inspect

from testcontainers.postgres import PostgresContainer

from alembic import command
from alembic.config import Config


def test_migration_creates_expected_tables():
    with PostgresContainer("timescale/timescaledb-ha:pg16") as postgres:
        db_url = postgres.get_connection_url().replace("postgresql://", "postgresql+psycopg://")

        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", db_url)
        command.upgrade(alembic_cfg, "head")

        from sqlalchemy import create_engine

        engine = create_engine(db_url)
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())

        assert "departments" in tables
        assert "users" in tables
        assert "audit_logs" in tables

        user_columns = {col["name"] for col in inspector.get_columns("users")}
        assert user_columns == {
            "user_id", "email", "hashed_password", "full_name",
            "role", "department_id", "is_active", "created_at",
        }
```

- [ ] **Step 8: Run test to verify it fails first (sanity check Testcontainers wiring)**

```bash
uv run pytest tests/test_migration.py -v
```

Expected: PASS immediately if Step 4-6 were done correctly — if it FAILS, read the error: a column-name mismatch means Step 6's manual review missed something; fix the migration file and rerun.

- [ ] **Step 9: Apply the migration to the local dev database**

```bash
uv run alembic upgrade head
```

Expected: output ending in `Running upgrade -> 0001, initial schema`.

- [ ] **Step 10: Verify tables exist in the dev database**

```bash
docker compose exec postgres psql -U pulseiq -d pulseiq -c "\dt"
```

Expected: lists `departments`, `users`, `audit_logs` (plus `alembic_version`).

- [ ] **Step 11: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add backend/alembic.ini backend/alembic
git add backend/tests/test_migration.py
git commit -m "feat: add Alembic migration for departments, users, audit_logs"
```

---

## Task 5: Password Hashing & JWT Utilities

**Files:**
- Create: `backend/app/core/security.py`
- Create: `backend/tests/test_security.py`

**Interfaces:**
- Consumes: `app.core.config.settings` (Task 2)
- Produces: `hash_password(plain: str) -> str`; `verify_password(plain: str, hashed: str) -> bool`; `create_access_token(user_id: uuid.UUID, role: str, department_id: uuid.UUID | None) -> str`; `create_refresh_token(user_id: uuid.UUID) -> str`; `decode_token(token: str) -> dict` (raises `jose.JWTError` on invalid/expired token).

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_security.py`:
```python
import uuid

import pytest
from jose import jwt, JWTError

from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_hash_password_and_verify_roundtrip():
    hashed = hash_password("correct-horse-battery-staple")
    assert hashed != "correct-horse-battery-staple"
    assert verify_password("correct-horse-battery-staple", hashed) is True


def test_verify_password_rejects_wrong_password():
    hashed = hash_password("correct-horse-battery-staple")
    assert verify_password("wrong-password", hashed) is False


def test_access_token_contains_expected_claims_and_expiry():
    user_id = uuid.uuid4()
    dept_id = uuid.uuid4()
    token = create_access_token(user_id=user_id, role="operations_manager", department_id=dept_id)

    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
    assert payload["sub"] == str(user_id)
    assert payload["role"] == "operations_manager"
    assert payload["department_id"] == str(dept_id)
    assert payload["type"] == "access"

    lifetime_seconds = payload["exp"] - payload["iat"]
    assert lifetime_seconds == 15 * 60


def test_refresh_token_has_24_hour_expiry():
    user_id = uuid.uuid4()
    token = create_refresh_token(user_id=user_id)

    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"])
    assert payload["sub"] == str(user_id)
    assert payload["type"] == "refresh"

    lifetime_seconds = payload["exp"] - payload["iat"]
    assert lifetime_seconds == 24 * 60 * 60


def test_decode_token_raises_on_garbage_token():
    with pytest.raises(JWTError):
        decode_token("not-a-real-token")
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_security.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.core.security'`.

- [ ] **Step 3: Write `app/core/security.py`**

```python
import uuid
from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext

from app.core.config import settings

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
_ALGORITHM = "HS256"


def hash_password(plain: str) -> str:
    return _pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd_context.verify(plain, hashed)


def _create_token(subject: str, token_type: str, expires_delta: timedelta, extra_claims: dict | None = None) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "type": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=_ALGORITHM)


def create_access_token(user_id: uuid.UUID, role: str, department_id: uuid.UUID | None) -> str:
    return _create_token(
        subject=str(user_id),
        token_type="access",
        expires_delta=timedelta(minutes=settings.jwt_access_token_expire_minutes),
        extra_claims={
            "role": role,
            "department_id": str(department_id) if department_id else None,
        },
    )


def create_refresh_token(user_id: uuid.UUID) -> str:
    return _create_token(
        subject=str(user_id),
        token_type="refresh",
        expires_delta=timedelta(hours=settings.jwt_refresh_token_expire_hours),
    )


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[_ALGORITHM])
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest tests/test_security.py -v
```

Expected: PASS — `5 passed`.

- [ ] **Step 5: Commit**

```bash
git add backend/app/core/security.py backend/tests/test_security.py
git commit -m "feat: add password hashing and JWT token utilities"
```

---

## Task 6: Auth Schemas & Service Layer

**Files:**
- Create: `backend/app/schemas/__init__.py`
- Create: `backend/app/schemas/auth.py`
- Create: `backend/app/services/__init__.py`
- Create: `backend/app/services/auth_service.py`
- Create: `backend/tests/test_auth_service.py`

**Interfaces:**
- Consumes: `app.models.user.User`, `UserRole` (Task 3); `hash_password`, `verify_password`, `create_access_token`, `create_refresh_token`, `decode_token` (Task 5); `app.models.audit_log.AuditLog` (Task 3)
- Produces: `TokenResponse` (Pydantic model: `access_token: str`, `refresh_token: str`, `token_type: str = "bearer"`); `LoginRequest` (Pydantic: `email: str`, `password: str`); `authenticate_user(db: Session, email: str, password: str) -> User | None`; `issue_tokens_for_user(db: Session, user: User, ip_address: str | None) -> TokenResponse`; `refresh_access_token(db: Session, refresh_token: str) -> TokenResponse` (raises `ValueError` on invalid/expired/wrong-type token).

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_auth_service.py`:
```python
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from testcontainers.postgres import PostgresContainer

from app.core.security import create_refresh_token, decode_token, hash_password
from app.db.base import Base
from app.models.user import User, UserRole
from app.services.auth_service import authenticate_user, issue_tokens_for_user, refresh_access_token


@pytest.fixture(scope="module")
def db_session():
    with PostgresContainer("timescale/timescaledb-ha:pg16") as postgres:
        db_url = postgres.get_connection_url().replace("postgresql://", "postgresql+psycopg://")
        engine = create_engine(db_url)
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            yield session


@pytest.fixture
def test_user(db_session):
    user = User(
        email="ops@hospital.org",
        hashed_password=hash_password("correct-password"),
        full_name="Ops Manager",
        role=UserRole.OPERATIONS_MANAGER,
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    yield user
    db_session.delete(user)
    db_session.commit()


def test_authenticate_user_succeeds_with_correct_password(db_session, test_user):
    result = authenticate_user(db_session, "ops@hospital.org", "correct-password")
    assert result is not None
    assert result.user_id == test_user.user_id


def test_authenticate_user_fails_with_wrong_password(db_session, test_user):
    result = authenticate_user(db_session, "ops@hospital.org", "wrong-password")
    assert result is None


def test_authenticate_user_fails_for_unknown_email(db_session):
    result = authenticate_user(db_session, "nobody@hospital.org", "whatever")
    assert result is None


def test_issue_tokens_for_user_writes_audit_log(db_session, test_user):
    from app.models.audit_log import AuditLog

    tokens = issue_tokens_for_user(db_session, test_user, ip_address="127.0.0.1")
    assert tokens.access_token
    assert tokens.refresh_token
    assert tokens.token_type == "bearer"

    log = (
        db_session.query(AuditLog)
        .filter(AuditLog.user_id == test_user.user_id, AuditLog.action == "login")
        .order_by(AuditLog.created_at.desc())
        .first()
    )
    assert log is not None
    assert log.ip_address == "127.0.0.1"


def test_refresh_access_token_issues_new_pair(db_session, test_user):
    refresh_token = create_refresh_token(user_id=test_user.user_id)
    new_tokens = refresh_access_token(db_session, refresh_token)

    payload = decode_token(new_tokens.access_token)
    assert payload["sub"] == str(test_user.user_id)
    assert payload["type"] == "access"


def test_refresh_access_token_rejects_access_token_used_as_refresh(db_session, test_user):
    from app.core.security import create_access_token

    access_token = create_access_token(user_id=test_user.user_id, role="operations_manager", department_id=None)

    with pytest.raises(ValueError):
        refresh_access_token(db_session, access_token)


def test_refresh_access_token_rejects_token_for_nonexistent_user(db_session):
    fake_refresh = create_refresh_token(user_id=uuid.uuid4())

    with pytest.raises(ValueError):
        refresh_access_token(db_session, fake_refresh)
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_auth_service.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'app.services'`.

- [ ] **Step 3: Write `app/schemas/auth.py`**

```python
from pydantic import BaseModel, EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
```

- [ ] **Step 4: Write `app/services/auth_service.py`**

```python
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.auth import TokenResponse


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    user = db.query(User).filter(User.email == email, User.is_active.is_(True)).first()
    if user is None:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def issue_tokens_for_user(db: Session, user: User, ip_address: str | None) -> TokenResponse:
    access_token = create_access_token(
        user_id=user.user_id, role=user.role.value, department_id=user.department_id
    )
    refresh_token = create_refresh_token(user_id=user.user_id)

    db.add(
        AuditLog(
            user_id=user.user_id,
            action="login",
            ip_address=ip_address,
        )
    )
    db.commit()

    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


def refresh_access_token(db: Session, refresh_token: str) -> TokenResponse:
    try:
        payload = decode_token(refresh_token)
    except Exception as exc:
        raise ValueError("Invalid or expired refresh token") from exc

    if payload.get("type") != "refresh":
        raise ValueError("Token is not a refresh token")

    user = db.query(User).filter(User.user_id == payload["sub"], User.is_active.is_(True)).first()
    if user is None:
        raise ValueError("User not found or inactive")

    new_access_token = create_access_token(
        user_id=user.user_id, role=user.role.value, department_id=user.department_id
    )
    new_refresh_token = create_refresh_token(user_id=user.user_id)

    db.add(AuditLog(user_id=user.user_id, action="token_refresh"))
    db.commit()

    return TokenResponse(access_token=new_access_token, refresh_token=new_refresh_token)
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
uv run pytest tests/test_auth_service.py -v
```

Expected: PASS — `7 passed`.

- [ ] **Step 6: Commit**

```bash
git add backend/app/schemas backend/app/services backend/tests/test_auth_service.py
git commit -m "feat: add auth service layer with login and token refresh logic"
```

---

## Task 7: Auth API Routes & Current-User Dependency

**Files:**
- Create: `backend/app/api/__init__.py`
- Create: `backend/app/api/v1/__init__.py`
- Create: `backend/app/api/v1/router.py`
- Create: `backend/app/api/v1/auth.py`
- Create: `backend/app/api/deps.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_auth_routes.py`

**Interfaces:**
- Consumes: `app.services.auth_service.*` (Task 6), `app.schemas.auth.*` (Task 6), `app.db.session.get_db` (Task 2), `app.core.security.decode_token` (Task 5), `app.models.user.User`, `UserRole` (Task 3)
- Produces: `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`; `get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User` dependency usable by any future protected route; `require_role(*roles: UserRole)` dependency factory that 403s if `current_user.role` isn't in `roles`.

- [ ] **Step 1: Write the failing tests**

`backend/tests/test_auth_routes.py`:
```python
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from testcontainers.postgres import PostgresContainer

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User, UserRole


@pytest.fixture(scope="module")
def engine():
    with PostgresContainer("timescale/timescaledb-ha:pg16") as postgres:
        db_url = postgres.get_connection_url().replace("postgresql://", "postgresql+psycopg://")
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
def seeded_user(engine):
    TestSessionLocal = sessionmaker(bind=engine)
    db = TestSessionLocal()
    user = User(
        email="ops@hospital.org",
        hashed_password=hash_password("correct-password"),
        full_name="Ops Manager",
        role=UserRole.OPERATIONS_MANAGER,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    yield user
    db.delete(user)
    db.commit()
    db.close()


def test_login_with_correct_credentials_returns_tokens(client, seeded_user):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "ops@hospital.org", "password": "correct-password"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["token_type"] == "bearer"


def test_login_with_wrong_password_returns_401(client, seeded_user):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "ops@hospital.org", "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_me_without_token_returns_401(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_me_with_valid_token_returns_user(client, seeded_user):
    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": "ops@hospital.org", "password": "correct-password"},
    )
    access_token = login_response.json()["access_token"]

    response = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == "ops@hospital.org"
    assert response.json()["role"] == "operations_manager"


def test_refresh_with_valid_refresh_token_returns_new_pair(client, seeded_user):
    login_response = client.post(
        "/api/v1/auth/login",
        json={"email": "ops@hospital.org", "password": "correct-password"},
    )
    refresh_token = login_response.json()["refresh_token"]

    response = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_refresh_with_garbage_token_returns_401(client):
    response = client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-token"})
    assert response.status_code == 401
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest tests/test_auth_routes.py -v
```

Expected: FAIL — `404 Not Found` for `/api/v1/auth/login` (route doesn't exist yet), or `ModuleNotFoundError` for `app.api`.

- [ ] **Step 3: Write `app/api/deps.py`**

```python
import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if token is None:
        raise unauthorized

    try:
        payload = decode_token(token)
    except JWTError as exc:
        raise unauthorized from exc

    if payload.get("type") != "access":
        raise unauthorized

    user = db.query(User).filter(User.user_id == uuid.UUID(payload["sub"])).first()
    if user is None or not user.is_active:
        raise unauthorized
    return user


def require_role(*roles: UserRole):
    def _check(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return current_user

    return _check
```

- [ ] **Step 4: Write `app/api/v1/auth.py`**

```python
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, RefreshRequest, TokenResponse
from app.services.auth_service import authenticate_user, issue_tokens_for_user, refresh_access_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    user = authenticate_user(db, payload.email, payload.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    client_ip = request.client.host if request.client else None
    return issue_tokens_for_user(db, user, ip_address=client_ip)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        return refresh_access_token(db, payload.refresh_token)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


@router.post("/logout")
def logout() -> dict[str, str]:
    return {"status": "logged out"}


@router.get("/me")
def me(current_user: User = Depends(get_current_user)) -> dict:
    return {
        "user_id": str(current_user.user_id),
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role.value,
        "department_id": str(current_user.department_id) if current_user.department_id else None,
    }
```

- [ ] **Step 5: Write `app/api/v1/router.py`**

```python
from fastapi import APIRouter

from app.api.v1 import auth

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
```

- [ ] **Step 6: Modify `app/main.py`** to mount the router

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router

app = FastAPI(title="PulseIQ API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
```

- [ ] **Step 7: Run tests to verify they pass**

```bash
uv run pytest tests/test_auth_routes.py -v
```

Expected: PASS — `6 passed`.

- [ ] **Step 8: Run the full backend test suite to check for regressions**

```bash
uv run pytest -v
```

Expected: all tests across `test_health.py`, `test_models.py`, `test_migration.py`, `test_security.py`, `test_auth_service.py`, `test_auth_routes.py` PASS.

- [ ] **Step 9: Commit**

```bash
git add backend/app/api backend/app/main.py backend/tests/test_auth_routes.py
git commit -m "feat: add auth API routes and current-user dependency"
```

---

## Task 8: Seed Script for Local Dev Login

**Files:**
- Create: `backend/app/db/seed.py`

**Interfaces:**
- Consumes: `app.db.session.SessionLocal` (Task 2), `app.models.user.User`, `UserRole`, `app.models.department.Department` (Task 3), `hash_password` (Task 5)
- Produces: a runnable script that inserts one `Department` ("Emergency", "ED") and one `User` (`admin@pulseiq.dev` / `changeme123`, role `system_admin`) if they don't already exist — this is what you log in with locally to exercise Task 9's frontend.

- [ ] **Step 1: Write `app/db/seed.py`**

```python
from app.db.session import SessionLocal
from app.core.security import hash_password
from app.models.department import Department
from app.models.user import User, UserRole


def seed() -> None:
    db = SessionLocal()
    try:
        dept = db.query(Department).filter(Department.name == "Emergency").first()
        if dept is None:
            dept = Department(name="Emergency", type="ED")
            db.add(dept)
            db.commit()
            db.refresh(dept)

        existing = db.query(User).filter(User.email == "admin@pulseiq.dev").first()
        if existing is None:
            admin = User(
                email="admin@pulseiq.dev",
                hashed_password=hash_password("changeme123"),
                full_name="PulseIQ Admin",
                role=UserRole.SYSTEM_ADMIN,
                department_id=None,
                is_active=True,
            )
            db.add(admin)
            db.commit()
            print("Seeded admin@pulseiq.dev / changeme123")
        else:
            print("Admin user already exists, skipping")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
```

- [ ] **Step 2: Run the seed script against the local dev database**

```bash
cd /Users/main/Documents/PulseIQ/backend
uv run python -m app.db.seed
```

Expected: `Seeded admin@pulseiq.dev / changeme123` (or `already exists` on rerun — running it twice must not error).

- [ ] **Step 3: Verify manually via curl**

```bash
curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@pulseiq.dev", "password": "changeme123"}'
```

(Requires the backend running — see Task 9 Step 1 for the run command. If not yet running, start it now: `uv run uvicorn app.main:app --reload --port 8000` in a separate terminal.)

Expected: JSON with `access_token`, `refresh_token`, `token_type: "bearer"`.

- [ ] **Step 4: Commit**

```bash
git add backend/app/db/seed.py
git commit -m "feat: add local dev seed script for admin user"
```

---

## Task 9: Frontend Scaffold — Next.js, API Client, Login Page

**Files:**
- Create: `frontend/package.json` (via `create-next-app`)
- Create: `frontend/src/lib/api-client.ts`
- Create: `frontend/src/lib/auth.ts`
- Create: `frontend/src/app/login/page.tsx`
- Create: `frontend/.env.local.example`
- Create: `frontend/README.md`

**Interfaces:**
- Produces: `apiClient.post<T>(path: string, body: unknown) -> Promise<T>` and `apiClient.get<T>(path: string) -> Promise<T>` (typed fetch wrapper, base URL from `NEXT_PUBLIC_API_URL`); `login(email: string, password: string) -> Promise<void>` (calls the backend, stores tokens as httpOnly cookies via a Next.js Route Handler, since client-side JS cannot set httpOnly cookies directly); a `/login` page with an email/password form.

- [ ] **Step 1: Scaffold the Next.js app**

```bash
cd /Users/main/Documents/PulseIQ
pnpm dlx create-next-app@latest frontend --typescript --tailwind --app --no-src-dir=false --import-alias "@/*" --eslint --use-pnpm
```

Answer prompts: Turbopack — no (keep default webpack for stability at this stage, matches SRS assumptions); everything else default.

- [ ] **Step 2: Add shadcn/ui**

```bash
cd frontend
pnpm dlx shadcn@latest init -d
pnpm dlx shadcn@latest add button input label card
```

Expected: creates `components.json`, `src/components/ui/{button,input,label,card}.tsx`.

- [ ] **Step 3: Write `frontend/.env.local.example`**

```bash
NEXT_PUBLIC_API_URL=http://localhost:8000
```

```bash
cp .env.local.example .env.local
```

- [ ] **Step 4: Write `frontend/src/lib/api-client.ts`**

```typescript
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: response.statusText }));
    throw new ApiError(response.status, body.detail ?? "Request failed");
  }

  return response.json() as Promise<T>;
}

export const apiClient = {
  get: <T>(path: string, options?: RequestInit) => request<T>(path, { ...options, method: "GET" }),
  post: <T>(path: string, body: unknown, options?: RequestInit) =>
    request<T>(path, { ...options, method: "POST", body: JSON.stringify(body) }),
};
```

- [ ] **Step 5: Write the login Route Handler** — `frontend/src/app/api/login/route.ts`

```typescript
import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function POST(request: NextRequest) {
  const { email, password } = await request.json();

  const backendResponse = await fetch(`${API_BASE_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

  if (!backendResponse.ok) {
    const body = await backendResponse.json().catch(() => ({ detail: "Login failed" }));
    return NextResponse.json({ detail: body.detail }, { status: backendResponse.status });
  }

  const { access_token, refresh_token } = await backendResponse.json();
  const cookieStore = await cookies();

  cookieStore.set("access_token", access_token, {
    httpOnly: true,
    sameSite: "lax",
    maxAge: 15 * 60,
    path: "/",
  });
  cookieStore.set("refresh_token", refresh_token, {
    httpOnly: true,
    sameSite: "lax",
    maxAge: 24 * 60 * 60,
    path: "/",
  });

  return NextResponse.json({ status: "ok" });
}
```

- [ ] **Step 6: Write `frontend/src/lib/auth.ts`**

```typescript
export async function login(email: string, password: string): Promise<void> {
  const response = await fetch("/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({ detail: "Login failed" }));
    throw new Error(body.detail ?? "Login failed");
  }
}
```

- [ ] **Step 7: Write `frontend/src/app/login/page.tsx`**

```tsx
"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { login } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setIsSubmitting(true);
    try {
      await login(email, password);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-muted/30">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>Sign in to PulseIQ</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="flex flex-col gap-4">
            <div className="flex flex-col gap-2">
              <Label htmlFor="email">Email</Label>
              <Input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <div className="flex flex-col gap-2">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            {error && <p className="text-sm text-destructive">{error}</p>}
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Signing in..." : "Sign in"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
```

- [ ] **Step 8: Write `frontend/README.md`**

```markdown
# PulseIQ Frontend

## Setup

1. `cp .env.local.example .env.local`
2. `pnpm install`
3. `pnpm dev` — runs on http://localhost:3000

Requires the backend running on http://localhost:8000 (see `../backend/README.md`).
```

- [ ] **Step 9: Manually verify the login page renders**

```bash
cd /Users/main/Documents/PulseIQ/frontend
pnpm dev &
sleep 3
curl -s http://localhost:3000/login | grep -o "Sign in to PulseIQ"
```

Expected: `Sign in to PulseIQ` printed (confirms the page renders with expected text). Stop the dev server afterward: `kill %1`.

- [ ] **Step 10: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add frontend
git commit -m "feat: add Next.js frontend scaffold with login page"
```

---

## Task 10: Protected Dashboard Route — Auth Guard & Placeholder Page

**Files:**
- Create: `frontend/src/middleware.ts`
- Create: `frontend/src/app/dashboard/page.tsx`
- Create: `frontend/src/app/api/logout/route.ts`
- Create: `frontend/src/app/api/me/route.ts`

**Interfaces:**
- Consumes: `access_token` httpOnly cookie set by Task 9's `/api/login` route
- Produces: middleware that redirects any request to `/dashboard` (or any future non-`/login` route) to `/login` when `access_token` cookie is absent; a `/dashboard` page that fetches `/api/v1/auth/me` (proxied through a Next.js route to attach the httpOnly cookie server-side) and displays the logged-in user's name, email, and role — proving the full round trip.

- [ ] **Step 1: Write `frontend/src/middleware.ts`**

```typescript
import { NextRequest, NextResponse } from "next/server";

const PUBLIC_PATHS = ["/login"];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  if (PUBLIC_PATHS.some((path) => pathname.startsWith(path)) || pathname.startsWith("/api")) {
    return NextResponse.next();
  }

  const accessToken = request.cookies.get("access_token");
  if (!accessToken) {
    const loginUrl = new URL("/login", request.url);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
```

- [ ] **Step 2: Write `frontend/src/app/api/me/route.ts`** (server-side proxy so the httpOnly cookie can be attached as a Bearer header)

```typescript
import { cookies } from "next/headers";
import { NextResponse } from "next/server";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function GET() {
  const cookieStore = await cookies();
  const accessToken = cookieStore.get("access_token")?.value;

  if (!accessToken) {
    return NextResponse.json({ detail: "Not authenticated" }, { status: 401 });
  }

  const backendResponse = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });

  const body = await backendResponse.json();
  return NextResponse.json(body, { status: backendResponse.status });
}
```

- [ ] **Step 3: Write `frontend/src/app/api/logout/route.ts`**

```typescript
import { cookies } from "next/headers";
import { NextResponse } from "next/server";

export async function POST() {
  const cookieStore = await cookies();
  cookieStore.delete("access_token");
  cookieStore.delete("refresh_token");
  return NextResponse.json({ status: "logged out" });
}
```

- [ ] **Step 4: Write `frontend/src/app/dashboard/page.tsx`**

```tsx
import { redirect } from "next/navigation";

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

export default async function DashboardPage() {
  const user = await getCurrentUser();

  if (!user) {
    redirect("/login");
  }

  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold">Hospital Operations Dashboard</h1>
      <p className="mt-4 text-muted-foreground">
        Signed in as <strong>{user.full_name}</strong> ({user.email}) — role:{" "}
        <code>{user.role}</code>
      </p>
      <p className="mt-2 text-sm text-muted-foreground">
        This is the Phase 1 placeholder. Module 1&apos;s real KPI dashboard arrives in Phase 2.
      </p>
    </div>
  );
}
```

- [ ] **Step 5: Manual end-to-end verification**

Start both services (if not already running):
```bash
cd /Users/main/Documents/PulseIQ/backend && uv run uvicorn app.main:app --reload --port 8000 &
cd /Users/main/Documents/PulseIQ/frontend && pnpm dev &
sleep 3
```

Verify the redirect-when-unauthenticated behavior:
```bash
curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" http://localhost:3000/dashboard
```

Expected: a 307/308 redirect to a URL containing `/login`.

Verify the full login round trip:
```bash
curl -s -c /tmp/pulseiq_cookies.txt -X POST http://localhost:3000/api/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@pulseiq.dev", "password": "changeme123"}'

curl -s -b /tmp/pulseiq_cookies.txt http://localhost:3000/dashboard | grep -o "Signed in as"
```

Expected: first command returns `{"status":"ok"}`; second prints `Signed in as`, confirming the dashboard rendered with the authenticated user's data.

Stop background processes: `kill %1 %2` (adjust job numbers as needed, or `pkill -f uvicorn` / `pkill -f "next dev"`).

- [ ] **Step 6: Commit**

```bash
cd /Users/main/Documents/PulseIQ
git add frontend/src/middleware.ts frontend/src/app/dashboard frontend/src/app/api/me frontend/src/app/api/logout
git commit -m "feat: add protected dashboard route with auth guard middleware"
```

---

## Self-Review Notes

**Spec coverage:** Every item in the Phase 1 design doc maps to a task — repo scaffold + Compose (Task 1), FastAPI skeleton + config + DB session (Task 2), the three Phase 1 tables (Task 3), Alembic migration (Task 4), password hashing + JWT utilities matching NFR-2.1 expiries exactly (Task 5), auth service layer with audit logging (Task 6), auth routes + current-user/role dependencies (Task 7), a seed script so there's something to log in with (Task 8), the Next.js login page with httpOnly cookie storage (Task 9), and the protected dashboard route proving the round trip (Task 10). Testing approach (Testcontainers, no mocked DB) is followed in Tasks 4, 6, and 7.

**Placeholder scan:** No TBD/TODO markers; every step has runnable commands or complete code, not descriptions of code.

**Type consistency:** `TokenResponse`, `LoginRequest`, `RefreshRequest` (Task 6) are consumed as-is by Task 7's routes. `UserRole` enum values are identical across Tasks 3, 5 (JWT claims), 6, and 7 (`require_role` dependency). `get_current_user` and `require_role` (Task 7) are the only auth dependencies introduced — later phases' protected routes should import these rather than reinventing them.
