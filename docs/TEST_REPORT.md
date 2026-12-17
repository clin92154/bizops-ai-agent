# Test Report — Milestone 02 (foundation acceptance)

**Status: Foundation GO — local and remote CI gates PASS; production NO-GO.**

## Remote CI acceptance — 2026-12-17

Verified source commit: [`8d1f46701325bc036a219dec682fd88781083172`](https://github.com/clin92154/bizops-ai-agent/commit/8d1f46701325bc036a219dec682fd88781083172). Evidence: [Backend CI run #1](https://github.com/clin92154/bizops-ai-agent/actions/runs/49989653656), completed successfully.

| Check | Result |
|---|---|
| Python 3.12 dependency install / Ruff | PASS |
| Unit/API tests | 45 passed, 1 warning; 90% app statement coverage |
| Alembic offline SQL | PASS |
| Compose config / image build / service startup and migration | PASS |
| Synthetic data seed | PASS |
| Real PostgreSQL 16 integration and RLS suite | 8 passed, 1 warning |
| HTTP readiness | PASS; `{"status":"ready"}` |
| Backend and database health | Healthy |
| Disposable CI environment cleanup | PASS |

**53 tests passed, 0 failed, 0 skipped across the two CI jobs.** The 90% figure is unit/API statement coverage, not integration or security coverage. The PostgreSQL tests were executed against a real container, rather than the local fake repositories.

Non-blocking warnings: Starlette/AnyIO BlockingPortal alias deprecation; checkout/setup-python targeting deprecated Node.js 20 (runner used Node.js 24); Node punycode deprecation; pip root during image build. Track dependency upgrades and supply-chain hardening separately; no failure-driven code changes were required. These warnings are not vulnerability scan results.

M02 foundation acceptance is complete for the defined scope. Production is still NO-GO: full Agent/RAG/MCP/UI, vulnerability scanning, performance/load, operational monitoring, backup/restore, UAT and production deployment remain unverified. Branch protection/required-check enforcement is not verified. Image digest and exact PostgreSQL patch version are not recorded here.

## Historical local evidence (before remote CI)

| Check | Result | Scope |
|---|---|---|
| pytest + coverage | 45 passed, 8 skipped; 90% statement coverage | Python 3.13.5 in assistant environment; FakeRepository API tests, real Argon2/JWT, pure logic and auxiliary SQLite arithmetic fixture |
| PostgreSQL migration offline SQL | PASS generation | `alembic upgrade head --sql`; no PostgreSQL server execution |
| Downgrade SQL generation | PASS generation | `alembic downgrade 0001_foundation:base --sql`; no actual rollback |
| OpenAPI export | PASS | 8 registered paths from FastAPI app |
| Local Uvicorn HTTP smoke | PASS | actual loopback HTTP: /health/live 200; /openapi.json 200 (8 paths); /health/ready 503 as expected without DB |
| Python bytecode compilation | PASS | source syntax, not runtime integration |
| PostgreSQL integration suite | NOT RUN (8 skipped) | PostgreSQL/psycopg absent; real database tests intentionally opt-in |
| Docker build / startup / seed | NOT RUN | Docker unavailable in authoring environment |
| Ruff | NOT RUN | Ruff unavailable locally; workflow includes lint |
| GitHub Actions / branch protections | NOT RUN / NOT CONFIGURED | no push or repo mutation |
| Performance / vulnerability scan / UAT | NOT RUN | not in this local validation stage |

Exact local pytest output: [pytest-local.txt](verification/pytest-local.txt). [Migration SQL](database/0001_foundation.sql). [OpenAPI](openapi.json). Unit tests replace the actual identity and analytics repository dependencies; 90% is app source statement coverage, including imported model definitions; not database/security coverage. No reported speedup, SLA, deployment or production proof. Python 3.12 was subsequently verified in remote CI. Top-level dependencies pinned; transitive lock/hash, base image digest and Actions SHA pinning remain future supply-chain hardening work.

## Reproduce / triage

Follow root README. Run in a fresh test Compose project, verify migration and seed, then run `test` service. If a test fails, inspect `docker compose ps -a`, backend and DB logs, service DNS/TCP, migration state and grants; do not weaken RLS or use the migrator for API access to make tests pass. The first remote gate passed as documented above. Re-run the checks after implementation changes; record actual run links, test counts and deployment artifacts.
