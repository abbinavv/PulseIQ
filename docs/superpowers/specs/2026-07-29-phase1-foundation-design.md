# Phase 1: Foundation — Design

**Date:** 2026-07-29
**Status:** Approved
**Parent spec:** [2026-07-29-pulseiq-srs-prd-design.md](./2026-07-29-pulseiq-srs-prd-design.md) (Section 9, Phase 1)

## Purpose

Stand up the skeleton every later PulseIQ module builds on: a working repo with a Next.js frontend and FastAPI backend talking to a real PostgreSQL database, with a real (if minimal) authentication flow. No ML, no FHIR ingestion, no Celery — those arrive in later phases per the SRS roadmap.

## Tech Choices (confirmed)

| Concern | Choice | Rationale |
|---|---|---|
| Backend framework | FastAPI (Python, async) | Already specified in SRS Section 10.1; single-language backend since all ML/optimization libraries (Section 7) are Python-only anyway — a Node/Go API gateway would just proxy to Python regardless |
| Python package manager | uv | Fast, single tool for venv + deps + lockfile; current standard for new FastAPI projects |
| ORM / migrations | SQLAlchemy 2.0 + Alembic | Matches SRS Section 10.1 exactly; mature, explicit, handles TimescaleDB hypertables and pgvector without friction |
| Frontend framework | Next.js (App Router) + TypeScript + Tailwind + shadcn/ui | Per SRS Section 10.1 |
| JS package manager | pnpm | Fast, disk-efficient, current default for new Next.js projects |
| Repo structure | Plain `/frontend` + `/backend` folders, single git repo, no monorepo tool | No Turborepo/Nx overhead until there are multiple frontend apps or shared packages to justify it |
| Local containerization | Docker Compose for **PostgreSQL (TimescaleDB+pgvector) and Redis only** | FastAPI and Next.js run natively with hot-reload for the fastest inner dev loop; Postgres extensions (TimescaleDB, pgvector) are real version-matching friction to install natively, so those two stay in Compose. Matches SRS Section 2.5 (Compose for dev, Kubernetes for prod) without paying Docker's rebuild tax on every code change |
| Auth (Phase 1) | Custom JWT (access 15min / refresh 24h, bcrypt password hashing) | Matches NFR-2.1's token expiry values exactly; RBAC roles modeled identically to the SRS matrix so swapping in Keycloak/OIDC later ([NFR-2.1](../superpowers/specs/2026-07-29-pulseiq-srs-prd-design.md#nfr-21-authentication)) changes only the identity provider, not the permission model |

## Repo Layout

```
PulseIQ/
├── docs/                              (existing)
├── backend/
│   ├── app/
│   │   ├── main.py                     FastAPI app entrypoint, router mounting, CORS
│   │   ├── core/
│   │   │   ├── config.py                Settings via pydantic-settings, reads .env
│   │   │   └── security.py               JWT encode/decode, password hashing, current-user dependency
│   │   ├── db/
│   │   │   ├── session.py                 SQLAlchemy engine + session factory
│   │   │   └── base.py                     Declarative base, import hook for Alembic autogenerate
│   │   ├── models/
│   │   │   ├── user.py                      User ORM model + Role enum
│   │   │   ├── department.py                 Department ORM model
│   │   │   └── audit_log.py                   AuditLog ORM model (append-only)
│   │   ├── schemas/
│   │   │   ├── user.py                         Pydantic request/response schemas
│   │   │   └── auth.py                          Login request, token response schemas
│   │   ├── api/v1/
│   │   │   ├── router.py                          Aggregates all v1 routes
│   │   │   └── auth.py                             /login, /refresh, /logout endpoints
│   │   └── services/
│   │       └── auth_service.py                      Login logic, token issuance
│   ├── alembic/
│   │   ├── versions/                                  Migration scripts
│   │   └── env.py
│   ├── tests/
│   │   └── test_auth.py                                 Login/refresh/protected-route tests
│   ├── pyproject.toml
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── login/page.tsx                            Login form
│   │   │   ├── (protected)/layout.tsx                     Auth guard wrapper
│   │   │   ├── (protected)/dashboard/page.tsx               Placeholder page proving the round-trip
│   │   │   └── layout.tsx                                    Root layout, icon-rail nav shell
│   │   ├── components/
│   │   │   └── nav/rail.tsx                                    Icon-rail navigation (from earlier mockup)
│   │   └── lib/
│   │       ├── api-client.ts                                     Typed fetch wrapper, attaches JWT
│   │       └── auth.ts                                             Token storage/refresh logic
│   ├── package.json
│   └── .env.local.example
├── docker-compose.yml                                                Postgres (TimescaleDB+pgvector) + Redis
├── .gitignore
└── README.md                                                           Setup instructions
```

## Data Model (Phase 1 subset)

Only what auth and the RBAC matrix need — the full schema from SRS Section 5.1 is built out incrementally as each owning module arrives.

```sql
CREATE TYPE user_role AS ENUM (
  'system_admin', 'operations_manager', 'department_head',
  'ed_manager', 'data_analyst', 'auditor'
);

CREATE TABLE departments (
    department_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name TEXT NOT NULL,
    type TEXT NOT NULL,           -- ED / ICU / Medical / Surgical / ...
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE users (
    user_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT UNIQUE NOT NULL,
    hashed_password TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role user_role NOT NULL,
    department_id UUID REFERENCES departments(department_id),  -- nullable; null for admin/auditor
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE audit_logs (
    log_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(user_id),
    action TEXT NOT NULL,          -- e.g. 'login', 'login_failed', 'token_refresh'
    resource_type TEXT,
    resource_id UUID,
    ip_address TEXT,
    details JSONB,
    created_at TIMESTAMPTZ DEFAULT now()
);
```

This matches the entity names/shapes already defined in the parent SRS (Section 5.1) so later migrations extend rather than rename these tables.

## Auth Flow

1. `POST /api/v1/auth/login` — accepts email + password, verifies against `bcrypt` hash, issues:
   - Access token (JWT, 15 min expiry, contains `user_id`, `role`, `department_id`)
   - Refresh token (JWT, 24h expiry, rotated on use)
   - Logs an `audit_logs` row (`action=login` or `login_failed`)
2. `POST /api/v1/auth/refresh` — validates refresh token, issues a new access+refresh pair, rejects reused/expired refresh tokens
3. `POST /api/v1/auth/logout` — client-side token discard; no server-side session to invalidate at this stage (no Redis-backed session blacklist yet — deferred to the phase that introduces Keycloak)
4. Protected routes use a FastAPI dependency (`get_current_user`) that decodes the access token and 401s on failure; role-based route guards check `user.role` against an allowed-roles list per endpoint

Frontend: JWT stored in an httpOnly cookie (not localStorage, to reduce XSS exposure even at this early stage); a Next.js middleware or protected-layout check redirects unauthenticated requests to `/login`.

## Testing

- Backend: pytest tests for login success/failure, token refresh, expired-token rejection, and role-based route access (401 vs 403 vs 200) — using Testcontainers for a real ephemeral Postgres instance rather than mocks, per the SRS's integration-testing approach (Section 8.1)
- Frontend: no E2E yet (Playwright arrives with the first real feature in Phase 2); a smoke check that the login page renders and the protected route redirects when unauthenticated is sufficient here

## Out of Scope for Phase 1

ML models, FHIR/ADT ingestion, Celery/Redis background jobs, RAG/LLM, WebSocket real-time updates, Keycloak/OIDC, Kubernetes deployment config. These arrive in Phases 2–8 per the SRS roadmap (Section 9).
