# BizOps AI — Enterprise Business Intelligence & Decision Agent

> **Milestone 02 · Backend Foundation v0.2.0**  
> Unit 01 architecture baseline preserved. **Foundation GO:** [Backend CI #1](https://github.com/clin92154/bizops-ai-agent/actions/runs/49989653656) passed on 2026-12-17: 45 unit/API + 8 real PostgreSQL integration tests (53 total), 90% unit/API app statement coverage. Docker, migration, seed and HTTP readiness verified. **Production NO-GO.** All data is synthetic.

BizOps AI is a production-oriented portfolio project for governed retail analytics. The long-term goal is an evidence-backed Agent using SQL, RAG and MCP; this milestone delivers a controlled analytics API before adding any LLM. No business write or arbitrary SQL endpoint.

```mermaid
flowchart LR
    C[API client] --> F[FastAPI]
    F --> I[Identity module - ORM]
    F --> A[Analytics module - fixed SQL]
    I -->|identity reader| P[(PostgreSQL)]
    A -->|analytics reader and RLS| P
    M[Alembic and optional seed] --> P
```

## Quick start — Windows PowerShell / Linux

Prerequisites: Docker Desktop running (Compose v2 with `--wait`), Python 3.12 or compatible local Python, a fresh project directory. From this root directory:

```powershell
# 1. Generate .env; no secrets printed, refuses overwrite
python scripts/init_env.py

# 2. Build/start DB, migrate, then start backend
# DB is private; API bound to 127.0.0.1:8000
# First dependency installation requires internet access
docker compose up -d --build --wait --wait-timeout 180 backend

# 3. Seed once on a fresh migrated database (nonempty DB refused)
docker compose run --rm --build seed

# 4. Inspect status
docker compose ps -a
Invoke-RestMethod http://127.0.0.1:8000/health/live
Invoke-RestMethod http://127.0.0.1:8000/health/ready
```

On Linux/macOS, use `curl --fail http://127.0.0.1:8000/health/ready`. Open **http://127.0.0.1:8000/docs**. If host port 8000 is in use, adjust BACKEND_PORT in `.env`. Keep the .env file private. Never commit it. If a project named `bizops-ai` already exists, use a different Compose project with `-p <name>` consistently; do not reuse unknown DB volumes.

### Try the API

1. In Swagger UI, expand `POST /api/v1/auth/login`, Try it out, email `manager@example.test`, password = local `DEMO_PASSWORD` in `.env`.
2. Copy the returned access token (keep private) into Swagger Authorize. Call `GET /api/v1/stores` and use the returned Taipei `store_id`.
3. Call `GET /api/v1/analytics/sales` with that ID, `start=2026-11-01`, `end=2026-12-01`. Expected demo net_sales = `440.00` TWD, order_count = 2, AOV = `295.00`. This is the golden fixture expectation, not a previously verified live response.
4. Try an unauthorized store ID: expect 403. Login as `analyst@example.test` to see both demo stores; `admin@example.test` has no analytics permission. All three use the generated local demo password. No admin management API yet.

Health URLs: `/health/live`, `/health/ready`. API contract: [docs/API_DESIGN.md](docs/API_DESIGN.md). Avoid posting token or `.env` contents in screenshots or issue reports.

## Test (local unit/API)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest tests/unit -q --cov=app --cov-report=term-missing
ruff check app tests scripts migrations
alembic upgrade head --sql
cd ..
```

On Linux/macOS, activate with `source .venv/bin/activate`. The unit/API suite needs no database credentials, LLM key or Docker. Fake repository tests are not equivalent to PostgreSQL RLS verification.

## Real PostgreSQL integration gate (separate disposable test project)

```powershell
python scripts/init_env.py --test --output .env.test
docker compose -p bizops-unit02-test --env-file .env.test up -d --build --wait --wait-timeout 180 backend
docker compose -p bizops-unit02-test --env-file .env.test run --rm --build seed
docker compose -p bizops-unit02-test --env-file .env.test run --rm --build test
```

The generator sets APP_ENV=test, DB_NAME=bizops_test and BACKEND_PORT=8001; the separate project name separates networks/volumes. Do not export conflicting DB environment variables in your shell. Run seed once. To clean up only the **disposable test** project after reviewing results:

```powershell
docker compose -p bizops-unit02-test --env-file .env.test down -v --remove-orphans
```

Development stop without deleting data: `docker compose down`. Do not use `down -v` against a valuable DB. Init scripts run only on empty PG data directories; changing .env alone does not rotate stored DB credentials. See [Security Design](docs/SECURITY_DESIGN.md).

### Troubleshooting

```powershell
docker compose ps -a
docker compose logs --tail=100 migrate backend db
docker compose exec backend python -c "import socket; print(socket.gethostbyname('db'))"
docker compose exec backend python -c "import socket; socket.create_connection(('db',5432),3).close(); print('TCP OK')"
docker compose exec db pg_isready -U bizops_migrator -d bizops_dev
```

If migration failed, check the `migrate` log and correct provisioning/config rather than granting the API role superuser. `docker compose config --quiet` validates configuration without printing secrets; avoid sharing fully expanded Compose config. `/health/ready` tests role connections/required tables, not full business correctness.

## Documentation

| Document | Scope |
|---|---|
| [PRD](docs/PRD.md) | Unit 01 target product requirements |
| [System design](docs/SYSTEM_DESIGN.md) | Unit 01 historical proposed architecture |
| [Architecture views](docs/architecture/README.md) | Unit 01 C4 and sequence diagrams |
| [Database design / ERD](docs/DATABASE_DESIGN.md) | Current schemas, relationships, metrics, indexes |
| [API design](docs/API_DESIGN.md) | Implemented and planned routes, contracts |
| [OpenAPI JSON](docs/openapi.json) | Generated API schema snapshot |
| [Security design](docs/SECURITY_DESIGN.md) | Role isolation, JWT, RLS boundary, threats |
| [Backend design](docs/BACKEND_DESIGN.md) | Module architecture, DI, transactions, deployment |
| [Test plan](docs/TEST_PLAN.md) | Unit, real PG, network, security gates |
| [Test report](docs/TEST_REPORT.md) | Local and remote CI evidence; outstanding production checks |
| [ADR index](docs/adr/README.md) | Original eight + three new decisions |
| [Learning tracker](docs/learning/TRACKER.md) | Unit 01 & 02 theory progress |
| [Unit 02 review](docs/learning/UNIT02_BACKEND_DATABASE.md) | Django bridge, interview and implementation review |

Unit 01 is historical target architecture. M02 documents and implemented source specify the current subset and refine it: synchronous SQLAlchemy, two DB runtime roles, fixed analytics SQL, reserved knowledge/runtime schemas. React, Nginx, LangGraph, vector search, MCP, agent routes, arbitrary SQL and cloud deployment remain future work.

## Roadmap / release status

| Milestone | Status |
|---|---|
| M01 — System design | Architecture candidate delivered |
| M02 — Backend and DB | Foundation accepted; 53 tests passed in CI |
| M03 — AI agent | Next — Unit 03 Part A learning |
| M04 — RAG and MCP | Planned |
| M05 — Production engineering | Planned |

[Backend CI #1](https://github.com/clin92154/bizops-ai-agent/actions/runs/49989653656) verified commit `8d1f467`. Configure branch protection/required checks manually if needed; enforcement is not verified. No production deployment or benchmark is claimed.
