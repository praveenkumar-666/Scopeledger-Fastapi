# ScopeLedger

A multi-tenant team task management backend built with **FastAPI**, **SQLAlchemy 2.0**, **Alembic**, and **PostgreSQL 17**, engineered for workspace isolation, role-based access control (RBAC), immutable audit trails, and containerized local orchestration via Docker Compose.

## Core Capabilities

- **Workspace Multi-Tenancy:** Isolates tasks, memberships, and activity histories per workspace, returning `404` on cross-workspace task access.
- **Role-Based Access Control (RBAC):** Enforces `owner`, `editor`, and `viewer` permissions across workspace and task endpoints, backed by a `UniqueConstraint(workspace_id, user_id)` on `WorkspaceMember`.
- **Immutable Audit Logs:** Records mutations (`action`, `entity_type`, `actor_id`) with pagination and filtering at `GET /workspaces/{workspace_id}/audit-logs`, ensuring entries survive task deletion.
- **Membership Visibility:** Lists workspace members and roles via `GET /workspaces/{workspace_id}/members`.
- **API & Transaction Hygiene:** Standardized trailing slashes to avoid `307` redirects, corrected `current_user` typing, and explicit `db.rollback()` guards on failed writes.
- **Automated Migrations & Startup:** Runs `alembic upgrade head` inside the `api` container before launching Uvicorn.

## Tech Stack

| Layer | Technology | Role in ScopeLedger |
| --- | --- | --- |
| API Framework | **FastAPI** | Routing, Pydantic validation, dependency injection, and OpenAPI schema generation. |
| ASGI Server | **Uvicorn** | Serves the FastAPI app on container port `8000`. |
| ORM | **SQLAlchemy 2.0** | Declarative models, constraints, session lifecycle, and rollback guards. |
| Migrations | **Alembic** | Schema version control (`alembic upgrade head`), wired to resolve `DATABASE_URL`. |
| Database | **PostgreSQL 17 (`postgres:17-alpine`)** | Relational storage with health checks and persistent named volume (`pgdata`). |
| DB Drivers | **psycopg / psycopg2** | PostgreSQL adapters used by SQLAlchemy/Alembic in the Linux image. |
| Testing | **pytest** | Integration tests covering RBAC, task CRUD, cross-tenant isolation, and audit logs. |
| Containerization | **Docker & Docker Compose** | Orchestrates `db` and `api` on a shared network with volume persistence. |

## Project Layout

```text
scopeledger/
├── alembic/
│   └── env.py            # Resolves DATABASE_URL / sqlalchemy.url for online & offline runs
├── app/
│   ├── database.py       # SQLAlchemy engine & settings-backed connection setup
│   ├── models.py         # ORM models (workspaces, members, tasks, audit_logs)
│   └── main.py           # FastAPI app & mounted routers
├── compose.yaml          # PostgreSQL 17 + FastAPI services and pgdata volume
├── Dockerfile            # Python 3.13-slim image build, dependency install, entrypoint
├── requirements.txt      # Pinned dependencies for the container image
└── README.md
```

## Architecture & Networking Notes

- **Port Mapping:** PostgreSQL runs on `5432` inside the Compose network and binds to `localhost:5433` on the host to avoid colliding with local PostgreSQL instances.
- **Service DNS:** Inside `compose.yaml`, `api` connects to PostgreSQL at host `db` (not `localhost`).
- **Environment Alignment:** `alembic/env.py` reads `DATABASE_URL`, while `compose.yaml` also passes `DATABASE_HOSTNAME`, `DATABASE_PORT`, `DATABASE_USERNAME`, `DATABASE_PASSWORD`, and `DATABASE_NAME` so `app/database.py` targets `db:5432` consistently.

## Prerequisites

- **Docker Desktop** (WSL2 backend on Windows)
- **Python 3.13** with a virtual environment (`venv`) for local `pytest` runs

## Setup & Running with Docker Compose

### 1. Set Environment Secrets

Export `DATABASE_PASSWORD` in your PowerShell session (or a gitignored `.env` file). Never commit real credentials:

```powershell
$env:DATABASE_PASSWORD="<password>"
```

### 2. Build and Start Services

Confirm `Dockerfile` casing and `requirements.txt` presence in the project root, then boot the stack:

```powershell
docker compose config
docker compose up -d --build --remove-orphans
```

### 3. Verify Health, Migrations & OpenAPI

```powershell
docker compose ps
docker compose exec api alembic current
Invoke-RestMethod http://localhost:8000/openapi.json | Select-Object -ExpandProperty info
```

Expected output:
- `db` is `Up` (`healthy`) on `0.0.0.0:5433->5432/tcp`.
- `api` stays `Up` and serves `http://localhost:8000`.
- `alembic current` reports the head revision (`87f54ccff430 (head)`).
- `/openapi.json` returns the service `title` and `version`.

## Local Development & Testing

```powershell
# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Run integration test suite
pytest

# Refresh container dependencies after package updates
python -m pip freeze > requirements.txt
```

## Troubleshooting

- **`COPY requirements.txt .` fails:** Regenerate `requirements.txt` from your active `venv` and drop any Windows-only or broken editable entries.
- **BuildKit misses Dockerfile:** Keep the file named `Dockerfile` (or explicitly set `dockerfile:` under `build:` in `compose.yaml`).
- **`api` exits with code 1 trying `localhost:5432`:** Ensure `compose.yaml` has no duplicate `api` definitions, `DATABASE_URL` uses `@db:5432/`, and both `alembic/env.py` and `DATABASE_*` variables are present.
- **Check logs:**
  ```powershell
  docker compose ps -a
  docker compose logs --tail=60 api
  ```

## Cleanup

```powershell
# Stop containers and network (keeps pgdata)
docker compose down

# Stop containers and delete persistent database volume (destructive)
docker compose down -v
```