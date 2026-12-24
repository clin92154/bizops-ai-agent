# Unit 04 · v0.4.0 Foundation 驗收紀錄

基準為 main 62ad444（v0.3.0）。以下均為合成資料，無付費模型流量。正式環境維持 NO-GO。

| 實測範圍 | 結果 |
|---|---|
| 本機 Python 3.12、PostgreSQL 16.2、pgvector 0.6.2 | 已有 seed 的 0002 升級、降回 0002、再升級到 0003；離線 SQL 產生與 Ruff 通過 |
| 本機 Unit/API/Eval | 91 passed，app statement coverage 67%（不含後續整合測試） |
| 本機直接整合 | 25 passed，3 個 live 另跑。含 DB grant、RLS、索引、版本、失敗重送與 MCP 服務 |
| 本機獨立服務 | 3 passed。HTTP Agent + Worker、SOP Worker + MCP、固定 consult 案例。合計 119 個不同測試 |
| 5 筆固定檢索 | Recall@5、Precision@1、MRR 均 1.0，僅驗證小型精確詞彙樣本 |
| 本機 HTTP | 登入後單一用戶、5 情境各 4 次，20/20 預期結果，含正確拒絕。P95 97 ms，單次送件到查得約 0.57 s。無併發壓測 |
| 遠端 Docker 基準 | [e29d936 · Actions 51506132633](https://github.com/clin92154/bizops-ai-agent/actions/runs/51506132633) 成功，91 + 24 + 2 = 117，包含 Compose、migration 回復與重升、實際 MCP 及 HTTP。後續補上索引與 20 次查詢兩個測試，最新結果見下方分支連結 |
| 遠端完整套件 | [Unit 04 GitHub Actions](https://github.com/clin92154/bizops-ai-agent/actions?query=branch%3Aunit04%2Frag-mcp-foundation) 檢查對應 SHA 的 unit、postgres-integration 和獨立 live 步驟 |

重現方式見 [README](../README.md) 與 [測試計畫](TEST_PLAN.md)。本機沒有 Docker，使用獨立程序；容器證據來自 GitHub runner。第一次本機整合未先啟動 HTTP API 而連線失敗，修正啟動順序後全數重跑。測試輸出仍有相依套件棄用警告。小樣本無法推論正式流量成功率，尚缺真實語意模型、成本基線、權限事故與災難復原演練。

---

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

---

# M03 Agent Foundation v0.3.0 — 2026-12-21

## Local verified evidence

Base GitHub main commit `feab1987060de49a343e2d90c3d38df8d5fc96bc`. Actual local snapshot plus v0.3 changes. Python 3.12.16; PostgreSQL 16.2 temporary isolated local server (pgserver package used for testing only, not runtime dependency); Fake provider. Docker CLI unavailable locally, thus container CI separate. Seeded Unit 02 revision 0001 before upgrading to 0002, provisioning runtime role without altering old credentials. No secrets or raw prompts included in logs.

| Check | Status / result |
|---|---|
| Ruff | PASS |
| Unit/API + Golden Evaluation | 82 passed (includes 45 baseline; 8 fake intent/tool cases), 75% app statement coverage |
| Alembic SQL generation | PASS (0001→0002 and fresh head) |
| Real PostgreSQL integration, worker stopped | 19 passed; one live-only test intentionally skipped |
| Separate actual Uvicorn + Worker HTTP smoke | 1 passed (11 deselected); 202→completed with 440.00 TWD, actual DB/worker |
| Worker metrics | completed=1, new claim=1, model ok=1 in isolated worker process |
| Total distinct passing tests | 102 |
| GitHub Actions / Docker Compose | PASS — see remote acceptance below |
| Real OpenAI provider | mocked SDK contract checked; no live key/call or fee |
| Production | NO-GO, see gate limitations |

Verified authorization (403/404 and no execution), DB role SQLSTATE 42501, concurrent same-key submit + SKIP LOCKED claim, lease expiry/fenced old worker, replay of saved immutable evidence, preferences, absent/zero baseline, retries, expiry, original business RLS and fixed metrics. First local integration attempt had a process-lifetime issue (DB stopped across sandbox commands); second exposed local HTTP proxy initialization; isolated same-command PG/API and trust_env=False local smoke resolved both, then passed. Dependencies emit Starlette and LangGraph pending-deprecation warnings, no test failures. No production SLO benchmark, real model eval, backup/restore, load/security scanning, arbitrary tool write or RAG/MCP claimed.

Local status: **Foundation GO** for the tested fake-provider/read-only scope; no production approval.

## GitHub Actions acceptance — 2026-12-21

**Foundation GO — local and remote CI gates PASS; production NO-GO.**

Verified code commit [`ee02905294ec9126d91df031a3f61a9192a4e84f`](https://github.com/clin92154/bizops-ai-agent/commit/ee02905294ec9126d91df031a3f61a9192a4e84f); [Backend and Agent CI run #50725393102](https://github.com/clin92154/bizops-ai-agent/actions/runs/50725393102), event `push`, both jobs completed with conclusion `success`. Read actual job logs.

| CI gate | Actual result |
|---|---|
| Python 3.12 install / Ruff | PASS; All checks passed |
| Unit/API/Golden eval | 82 passed, 2 warnings; 75% statement coverage (1033 statements, 254 missed) |
| Offline Alembic SQL | PASS |
| Compose config / image build / ephemeral secrets | PASS |
| Seed v0.2 baseline then upgrade to 0002 | PASS; populated PostgreSQL 16 container |
| PostgreSQL/RLS integration | 19 passed, 1 live-only test skipped, 2 warnings |
| Start separate Agent Worker | PASS |
| HTTP Agent Run/Worker | 1 passed, 11 deselected, 3 warnings; asserts completed and 440.00 TWD |
| Readiness / health | PASS; `{"status":"ready"}`; DB and backend healthy |
| CI cleanup | PASS |

**102 distinct tests passed, 0 failed**. The intentionally skipped live-only test is executed in the separate HTTP step. Source coverage is not business/security coverage; no measured production SLO or real OpenAI evaluation. Read actual [unit job](https://github.com/clin92154/bizops-ai-agent/actions/runs/50725393102/job/156526933084) and [PostgreSQL integration job](https://github.com/clin92154/bizops-ai-agent/actions/runs/50725393102/job/156527147726). Non-blocking warnings: Starlette/AnyIO and LangGraph deprecations, Node deprecations and pytest cache directory write warning during the non-root smoke test; tests passed, and no cache is needed to execute them. See local evidence above and [evaluation plan](EVALUATION_PLAN.md) for production gates not yet run.
