# BizOps AI — Enterprise Business Intelligence & Decision Agent

> **Milestone 04 · RAG & MCP Foundation v0.4.0**
>
> [操作指南、架構圖、ERD 與循序圖](docs/RAG_MCP.md) · [驗收](docs/TEST_REPORT.md) · [ADR](docs/adr/0014-knowledge.md)
>
> 新增 PostgreSQL + pgvector、文件版本與撤銷、獨立匯入 Worker、唯讀 MCP 和 POST /api/v1/agent/consult。離線雜湊向量與結構化答案可在無付費 API 的環境重現。正式環境尚未驗收。

### Previous baseline

> **Milestone 03 · Agent Foundation v0.3.0**
> Unit 01 design and Unit 02 verified backend preserved. Local acceptance: 82 unit/API/eval + 19 real PostgreSQL integration + 1 separate HTTP/worker smoke = **102 passed**. GitHub Actions: [CI PASS — run #50725393102](https://github.com/clin92154/bizops-ai-agent/actions/runs/50725393102) (102 distinct tests passed; 75% unit/API/eval statement coverage). [Test Report](docs/TEST_REPORT.md). **Foundation GO** for the fake-provider/read-only scope. **Production NO-GO**. All fixtures synthetic.

BizOps AI is a production-oriented portfolio project for governed retail analytics. v0.3.0 provides a durable, asynchronous LangGraph Agent for read-only net revenue and comparable periods. Fake model is default (zero API-key requirement); OpenAI is opt-in. Fixed business tools, explicit scope, fresh authorization, evidence, bounded runtime, PostgreSQL checkpoints and idempotency. No arbitrary SQL, business writes, RAG/MCP or production claims.

```mermaid
flowchart LR
  C[Client] --> A[FastAPI]
  A --> R[(PostgreSQL runtime)]
  W[Durable Worker] --> R
  W --> G[LangGraph]
  G --> M[Fake / OpenAI]
  G --> T[Fixed sales tool]
  T --> I[Fresh identity and store authorization]
  T --> B[(business reader and RLS)]
  G --> O[Metrics and optional traces]
```

## Quick start — Windows PowerShell / Linux

Prerequisites: Docker Desktop running (Compose v2 with `--wait`), Python 3.12 or compatible local Python, a fresh project directory. From this root directory:

```powershell
# 1. Generate .env; no secrets printed, refuses overwrite
python scripts/init_env.py

# 2. Build/start DB, migrate, then start backend
# DB is private; API bound to 127.0.0.1:8000
# First dependency installation requires internet access
docker compose up -d --build --wait --wait-timeout 180 backend mcp

# 3. Seed once on a fresh migrated database (nonempty DB refused)
docker compose run --rm --build seed

# 4. Start the background Agent worker
docker compose up -d --build worker ingestion

# 5. Inspect status
docker compose ps -a
Invoke-RestMethod http://127.0.0.1:8000/health/live
Invoke-RestMethod http://127.0.0.1:8000/health/ready
```

On Linux/macOS, use `curl --fail http://127.0.0.1:8000/health/ready`. Open **http://127.0.0.1:8000/docs**. If host port 8000 is in use, adjust BACKEND_PORT in `.env`. Keep the .env file private. Never commit it. If a project named `bizops-ai` already exists, use a different Compose project with `-p <name>` consistently; do not reuse unknown DB volumes.

### Try the API

1. In Swagger UI, expand `POST /api/v1/auth/login`, Try it out, email `manager@example.test`, password = local `DEMO_PASSWORD` in `.env`.
2. Copy the returned access token (keep private) into Swagger Authorize. Call `GET /api/v1/stores` and use the returned Taipei `store_id`.
3. Call `GET /api/v1/analytics/sales` with that ID, `start=2026-11-01`, `end=2026-12-01`. Expected demo net_sales = `440.00` TWD, order_count = 2, AOV = `295.00`. This golden fixture was verified in the local PostgreSQL test and Agent HTTP smoke.
4. Try an unauthorized store ID: expect 403. Login as `analyst@example.test` to see both demo stores; `admin@example.test` has no analytics permission. All three use the generated local demo password. No admin management API yet.

### Try the Agent (no API key required)

1. Login as the demo manager; use Swagger Authorize. POST `/api/v1/conversations` to create a conversation.
2. POST `/api/v1/agent/runs` with an `Idempotency-Key` header (e.g. demo-001, unique per new request). Use a store ID from /stores and the returned conversation ID:

```json
{"conversation_id":"<returned UUID>","question":"台北門市營收","store_id":1,"start":"2026-11-01","end":"2026-12-01"}
```

3. 202 means durable acceptance, not a finished task. GET /api/v1/agent/runs/{run_id} until terminal. Expected completed result: net_sales 440.00 TWD with evidence and source. Check status, period and evidence. For unknown intent or missing comparison baseline, status is insufficient_data. Unauthorized store 403; another owner's run 404.
4. GET/PUT/DELETE /api/v1/agent/preferences (summary/table) controls explicit cross-thread display preference.

To opt in to a supported real model, set LLM_PROVIDER=openai, OPENAI_MODEL and OPENAI_API_KEY privately in .env, then recreate worker. This sends the bounded question to the provider; evaluate and approve data policy/cost before use. Real model behavior is not live-verified by the default tests.

### Try SOP + revenue after login

```bash
docker compose exec ingestion python -m app.modules.knowledge.ingestion submit 1 SOP-001 scripts/demo_sop.md
```

Use the seeded manager in Swagger, POST /api/v1/agent/consult with
`{"mode":"both","store_id":1,"query":"缺貨","start":"2026-11-01","end":"2026-12-01"}`.
Expect TWD 440.00 and a versioned SOP citation once indexed. See [the walkthrough](docs/RAG_MCP.md) for revocation and recovery.

### Upgrade an existing v0.2 or v0.3 PostgreSQL 16 development database

Back up valuable data first. Keep the same DB volume/project and old credentials. Generate only the new secret:
```powershell
# Only for v0.2 installations without a runtime role
python scripts/add_runtime_secret.py
# Both v0.2 and v0.3 need these new settings before Compose reads the project
python scripts/add_knowledge_secrets.py
docker compose up -d --build --wait --wait-timeout 180 backend mcp
docker compose up -d --build worker ingestion
```
Provision-runtime creates dedicated runtime and ingestion roles before migrations; it refuses privileged roles and never rotates an existing password. Do not re-seed a nonempty database or use down -v. If upgrading an already-running environment, stop old Worker first, check migration and readiness; production requires controlled maintenance, secret provisioning, backup and review.

Health URLs: `/health/live`, `/health/ready`. API contract: [docs/API_DESIGN.md](docs/API_DESIGN.md). Avoid posting token or `.env` contents in screenshots or issue reports.

## Test (local unit/API)

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m pytest tests/unit tests/eval -q --cov=app --cov-report=term-missing
ruff check app tests scripts migrations
alembic upgrade head --sql
cd ..
```

On Linux/macOS, activate with `source .venv/bin/activate`. The unit/API suite needs no database credentials, LLM key or Docker. Fake repository tests are not equivalent to PostgreSQL RLS verification.

## Real PostgreSQL integration gate (separate disposable test project)

```powershell
python scripts/init_env.py --test --output .env.test
docker compose -p bizops-unit04-test --env-file .env.test up -d --build --wait --wait-timeout 180 backend mcp
docker compose -p bizops-unit04-test --env-file .env.test run --rm --build seed
docker compose -p bizops-unit04-test --env-file .env.test run --rm --build test
# Direct claim/recovery tests run with worker stopped; then use separate live smoke
docker compose -p bizops-unit04-test --env-file .env.test up -d --build worker ingestion
docker compose -p bizops-unit04-test --env-file .env.test run --rm --no-deps -e RUN_LIVE_AGENT_TESTS=1 test python -m pytest -q tests/integration -k 'test_live_agent_http_worker or test_live_consult'
```

The generator sets APP_ENV=test, DB_NAME=bizops_test and BACKEND_PORT=8001; the separate project name separates networks/volumes. Do not export conflicting DB environment variables in your shell. Run seed once. To clean up only the **disposable test** project after reviewing results:

```powershell
docker compose -p bizops-unit04-test --env-file .env.test down -v --remove-orphans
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
| [ADR index](docs/adr/README.md) | Architecture decisions |
| [Agent Design](docs/AGENT_DESIGN.md) | v0.3 graph, queue, evidence, API/worker topology |
| [Agent Security](docs/AGENT_SECURITY.md) | Scope, roles, threat model |
| [Evaluation Plan](docs/EVALUATION_PLAN.md) | Golden cases and quality gates |
| [Unit 03 review](docs/learning/UNIT03_AI_AGENT_ENGINEERING.md) | Agent engineering concepts |
| [Learning tracker](docs/learning/TRACKER.md) | Unit 01 & 02 theory progress |
| [Unit 02 review](docs/learning/UNIT02_BACKEND_DATABASE.md) | Django bridge, interview and implementation review |

Unit 01/02 historical sections describe their original baselines; v0.3 design supplements them with Agent Runtime role, worker, LangGraph and runtime schema. React/Nginx, trained semantic embeddings, cloud deployment, global quota and production hardening remain future work.

## Roadmap / release status

| Milestone | Status |
|---|---|
| M01 — System design | Architecture candidate delivered |
| M02 — Backend and DB | Foundation accepted; 53 tests passed in CI |
| M03 — AI agent | Foundation local GO; remote CI evidence in Test Report |
| M04 — RAG and MCP | Foundation implemented, production review pending |
| M05 — Production engineering | Planned |

[Backend CI #1](https://github.com/clin92154/bizops-ai-agent/actions/runs/49989653656) verified commit `8d1f467`. Configure branch protection/required checks manually if needed; enforcement is not verified. No production deployment or benchmark is claimed. Worker metrics internal port 9100; optional OTLP endpoint is configured only by deployment.
