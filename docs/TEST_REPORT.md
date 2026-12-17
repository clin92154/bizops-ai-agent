# Test Report — Milestone 02 (local verification)

**Status: Local unit/API gate PASS; PostgreSQL/Compose/remote CI gate NOT VERIFIED; production NO-GO.**

## Evidence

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

Exact local pytest output: [pytest-local.txt](verification/pytest-local.txt). [Migration SQL](database/0001_foundation.sql). [OpenAPI](openapi.json). Unit tests replace the actual identity and analytics repository dependencies; 90% is app source statement coverage, including imported model definitions; not database/security coverage. No reported speedup, SLA, deployment or production proof. Python 3.12 is Docker/CI target; dependency installation and that interpreter still need verification. Top-level dependencies pinned; transitive lock/hash, base image digest and Actions SHA pinning remain future supply-chain hardening work.

## Reproduce / triage

Follow root README. Run in a fresh test Compose project, verify migration and seed, then run `test` service. If a test fails, inspect `docker compose ps -a`, backend and DB logs, service DNS/TCP, migration state and grants; do not weaken RLS or use the migrator for API access to make tests pass. The generated code is an initial implementation candidate until that gate passes. Record actual CI run links, test counts, image digest and PG versions after executing it.
