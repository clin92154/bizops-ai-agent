# Backend Architecture — Milestone 02

Version 0.2.0 | Modular monolith; synchronous Python/SQLAlchemy, FastAPI routes are `def` and execute in the framework's threadpool. Future agent external I/O may adopt async clients with isolated sessions. This is an implemented source baseline, not a verified production deployment.

## 1. Components

```mermaid
flowchart LR
    C[Client / Swagger] --> M[Request ID middleware]
    M --> R[APIRouter and Pydantic]
    R --> A[Identity dependency]
    A --> IR[IdentityRepository and Session]
    R --> S[AnalyticsService]
    S --> AR[AnalyticsRepository]
    IR --> IE[Identity Engine and pool]
    AR --> RE[Reader Engine and pool]
    IE --> DB[(PostgreSQL)]
    RE --> DB
```

| Module / file | Responsibility |
|---|---|
| app/main.py | API composition, health, error envelope, log context |
| core/config.py | Pydantic Settings and safe SQLAlchemy URL construction |
| core/database.py | shared per-process Engine/Pool per role, declarative Base |
| core/errors.py | domain error codes and API contract |
| modules/identity | login, current account, grants; SQLAlchemy ORM for reads |
| modules/analytics | typed endpoints, service authorization and metrics, controlled SQL repository |
| security/password.py | Argon2id password hash/verify |
| security/jwt.py | token issue/verification |
| migrations/ | immutable Alembic revision, environment and candidate autogeneration |
| scripts/seed.py | local synthetic fixtures; single transaction |
| tests/ | fake dependency tests and real PG tests |

Router handles HTTP input/output; service enforces business rules; repository owns SQL; dependency providers compose objects. `Depends()` builds service/repository; unit tests substitute fake repositories via `app.dependency_overrides`. Identity repository creates and closes its ORM Session for each operation; analytics transaction holds connection only for a short fixed SQL query. No global Session; engine is reused per process. Decimal business calculations are deterministic. No repository self-commit in multi-step write workflow; seed uses one transaction. Future writer should use Unit of Work and explicit transaction boundaries.

## 2. Request sequence

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Router
    participant I as Identity repo
    participant S as Analytics service
    participant Q as Analytics repo
    participant D as PostgreSQL
    C->>R: GET /analytics/sales with JWT
    R->>R: Verify signature and claims
    R->>I: Load active principal and grants
    I->>D: ORM reads on identity role
    D-->>I: Principal records
    I-->>R: Trusted scope
    R->>S: Validated store_id and dates
    S->>S: Check permission and scope, convert dates
    S->>Q: Fixed sales query + trusted store IDs
    Q->>D: Read-only transaction, set local scope
    Q->>D: Bound SQL, RLS and aggregate CTEs
    D-->>Q: Numeric totals
    Q-->>S: Release transaction / connection
    S-->>R: Decimal metrics
    R-->>C: JSON + request ID
```

## 3. Deployment topology (local)

```mermaid
flowchart TD
    H[Host: 127.0.0.1:8000] --> B[Backend container: Uvicorn 8000]
    B -->|db:5432, identity and reader| P[(Postgres 16 container)]
    M[One-shot Alembic migrate] --> P
    E[Optional local seed] --> P
    T[Optional integration test container] --> B
    T --> P
    P --> V[(Named volume pgdata)]
```

DB init creates roles on first start. DB health uses TCP `pg_isready`; migration waits on DB, Backend waits for successful migration. `/health/live` only confirms process responsiveness, `/health/ready` checks required identity and business tables through actual role pools. Readiness does not prove every query or migration invariant. Compose only publishes loopback backend port; no Nginx/React in M02. Dockerfile non-root and dependency layer caching; `test` stage adds test tools separately. No Kubernetes deployment yet. The CI workflow defines separate unit and PostgreSQL jobs with ephemeral environment cleanup. Required branch status checks must be configured by repository owner, not automatically applied by YAML.

## 4. Django bridge (learning)

| Django | Current FastAPI equivalent |
|---|---|
| urls.py, views.py | APIRouter and endpoint |
| Django app | feature-based Python module |
| DRF serializers | Pydantic request/response schema |
| settings.py | Pydantic Settings |
| Model Manager / QuerySet | SQLAlchemy select + repository |
| transaction.atomic() | Session/Engine begin context |
| makemigrations / migrate | Alembic revision / upgrade |
| TestCase / TestClient | pytest fixture / FastAPI TestClient |

N+1 query: use selectinload/joinedload as appropriate for future ORM relation loading, observe query count per request. SQLAlchemy Session tracks identity map and transaction; not a global cache. Current analytics repository uses raw parameterized SQL for complex aggregation, identity uses ORM for CRUD-like reads. FastAPI was selected for API ergonomics, Pydantic/OpenAPI and DI; tradeoff is explicit integration of ORM, migrations and authentication. No claim of inherent speed advantage over Django.

## 5. Reliability, migration and future work

DB connect timeout 3s, pool acquisition 5s, statement timeout 5s, lock timeout 2s; not an end-to-end latency SLO. Configured readiness probes must have enough time for dependencies; current local probes are indicative. Pool pre_ping detects stale connections, not all failures. No automatic retry of non-idempotent writes. Unit 03 adds model adapter and controlled workflow after PG integration gate; Unit 04 adds knowledge/MCP; Unit 05 adds observability, evaluation, secure deployment. Migrations should follow expand/backfill/switch/contract, with rollback/backup strategy and old/new service compatibility. Do not downgrade a production database to recover dropped data.

References: [FastAPI dependencies](https://fastapi.tiangolo.com/tutorial/dependencies/), [SQLAlchemy Session](https://docs.sqlalchemy.org/en/20/orm/session_basics.html), [Docker Compose networking](https://docs.docker.com/compose/how-tos/networking/), [Kubernetes probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/), [Django ORM](https://docs.djangoproject.com/en/stable/topics/db/queries/).

## v0.3 Agent extension
[Agent Design](AGENT_DESIGN.md) adds app/modules/agent, durable runtime queue, separate worker process, optional provider and control/quality gates. Existing synchronous SQLAlchemy, readers, DI and modular monolith preserved.
