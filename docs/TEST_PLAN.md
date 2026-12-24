# Test Plan — Milestone 02

Goal: verifiable, reproducible foundation for Unit 03. Test isolated synthetic data only. Test layers: pure unit, API test via ASGI TestClient with fake repositories, portable SQL arithmetic regression (SQLite auxiliary only), actual PostgreSQL integration/role tests, live HTTP from Compose test container. No test should mutate production data. Integration tests explicitly require APP_ENV=test, DB_NAME=bizops_test and RUN_PG_TESTS=1.

| ID | Test scenario / expected outcome | Location | Verification |
|---|---|---|---|
| AUTH-01 | anonymous protected API → 401 | test_api.py | local pass |
| AUTH-02 | expired, bad signature, issuer/audience, missing exp, invalid sub, none/malformed token → 401 | test_api.py | local pass |
| AUTH-03 | correct/incorrect login, inactive account, unknown subject | test_api.py | local pass with fake identity repo |
| AUTH-04 | manager denied other store, role scope changes enforced on next request | test_api.py | local pass |
| AUTH-05 | admin not business reader | test_api.py | local pass |
| SEC-01 | Argon2id salt/verify, short key rejected | test_service_and_sql.py | local pass |
| SEC-02 | no raw password echoed on validation failure, DB error sanitized | test_api.py | local pass |
| SEC-03 | SQL-like store_id rejected; no raw SQL/agent route | test_api.py | local pass |
| API-01 | typed dates, bounded periods, pagination, statuses | test_api.py | local pass |
| API-02 | valid token, `/me`, catalog/orders, request ID and cache policy | test_api.py | local pass with fake repos |
| SQL-01 | fixed SQL: fan-out, date boundaries, pending exclusion, cross-period refund | test_service_and_sql.py | portable SQL pass, not PG proof |
| SQL-02 | deterministic Decimal sales and zero-order AOV | test_api.py, test_service_and_sql.py | local pass |
| HEALTH-01 | live, fake healthy DB, simulated DB failure → readiness 503; live remains 200 | test_api.py | local pass (mocked DB) |
| PG-01 | migrate from empty DB, seed, real JWT login and golden revenue | test_postgres.py / Compose | pending live PG |
| PG-02 | actual store list, catalog, authorized/denied orders, analyst/admin differences | test_postgres.py | pending live PG |
| PG-03 | RLS without WHERE, child table policies, empty scope, same pooled connection reused across scopes | test_postgres.py | pending live PG |
| PG-04 | reader cannot query password hashes or DELETE; identity cannot read business or UPDATE users | test_postgres.py | pending live PG |
| NET-01 | real HTTP via Compose service DNS, Uvicorn, health and authorized store lookup | test_postgres.py | pending live Docker |
| CI-01 | lint, unit suite, offline Alembic, build/start/seed, PG tests, live readiness | .github/workflows/backend-ci.yml | CI not run here |
| SEC-04 | arbitrary SQL cannot mutate GUC, unauthorized functions/views etc. | future SQL Guard | deferred; not exposed |
| AGENT-01 | prompt injection / invalid tool schema / run ownership | Unit 03–04 | deferred |
| PERF-01 | concurrency, EXPLAIN before/after, pool saturation and measured P95 | Unit 05 | deferred |
| OPS-01 | backup restore, rollback, dependency failure and monitoring | Unit 05 | deferred |

## Execution and quality gates

- Unit: `cd backend`, `python -m pytest tests/unit -q --cov=app --cov-report=term-missing`.
- PG: create `.env.test` using `python scripts/init_env.py --test --output .env.test`; separate `docker compose -p bizops-unit02-test --env-file .env.test up -d --build --wait backend`, seed once with `run --rm --build seed`, then `run --rm --build test` using the same project and env file. Test service only runs real PG integration cases. Teardown test project only; never remove development/production volume by accident.
- CI: unit/lint gate first, PostgreSQL/Compose gate second. Review logs, enable GitHub required checks separately. No deploy job configured.
- Acceptance: all mandatory unit/API and real PG tests pass; actual login and scoped sales match golden fixture; unauthorized DB/API access rejected; migration from clean DB and live HTTP work. No threshold of coverage alone establishes quality. Any failed/skipped mandatory PG gate blocks foundation sign-off.
- Production: requires deployment/security review, TLS, rate limiting, secret management, vulnerability scan, E2E, load, observability, backup/restore and UAT. M02 is not production ready.

References: [pytest fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html), [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/), [dependency override](https://fastapi.tiangolo.com/advanced/testing-dependencies/), [GitHub protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

## v0.3 Agent verification
[Evaluation Plan](EVALUATION_PLAN.md) adds schema/plan validation, fixed provider cases, real LangGraph, real PostgreSQL upgrade, queue claim concurrency, stale worker fencing, stored evidence uniqueness, owner ACL, bounded retries, preference isolation, and separate live API/worker smoke. CI requires both original and new suites.

## Unit 04 · v0.4.0 gates

Use the isolated test project in [README](../README.md). No development data. A failed assertion blocks CI. Unit tests run without PG. Run the direct integration suite before starting either worker. Run the live subset after starting both workers.

| Gate | Evidence and failure condition |
|---|---|
| P1 | Upgrade populated 0001 → 0002 → 0003, downgrade to 0002 in disposable CI, migrate again. Check indexes and denied grants. |
| P2 | Same hash, superseded version, failed encoder, three attempts, dead job, manual retry, immediate revoke. |
| P3 | Five fixed synthetic documents with one relevant ID per query. Require all at rank 1. Compare Recall@5, Precision@1 and MRR. |
| P4 | Real SDK handshake, discovery, input schema, missing argument, no bearer, wrong audience, wrong tool/store, timeout. |
| P5 | Real HTTP, both workers, exact TWD 440.00, current SOP ID, injection stored only as untrusted text, revoked document absent, no unauthorized evidence. |
| P6 | Five deterministic consult cases repeated four times after login, concurrency 1. Require all expected outcomes and nearest-rank P95 ≤ 5 s. Live publication smoke bounded by 20 s. |

Release review still needs diverse paraphrases and negatives, realistic source-to-index lag ≤10 min, task success ≥95%, no unauthorized retrieval/execution, target-load P95 ≤5s, paid cost ≤1.2× measured baseline and restore/incident drills. Offline zero spend cannot establish a relative paid cost.
