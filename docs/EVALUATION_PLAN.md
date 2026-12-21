# Agent evaluation & release gate

## Deterministic offline suite

`backend/tests/eval/golden.json` versioned synthetic classification cases; Fake provider only. Compare exact intent/tool and reject injection cases. This is a deterministic fixture regression, **not real LLM quality**. Unit tests exercise actual LangGraph, schema, prompt/SDK adapter mock, evidence arithmetic, retry, abstention, authorization and replay. PostgreSQL integration asserts business metrics, runtime/identity/reader denials, concurrent idempotency and claims, stale-write rejection, recovery, preferences, and no tool on denied/injection cases. Compose live smoke must use HTTP 202 and a separate worker and assert terminal result 440 TWD. Original Unit 02 tests retained, updated expected new API and readiness.

| Gate | Criterion |
|---|---|
| Static + unit | Ruff; 100% of deterministic tests pass; coverage recorded, not quality guarantee |
| Migration | offline SQL generation, upgrade populated v0.2 then true baseline analytics and agent integration |
| Security | every authorization/denial case passes, no unauthorized tool execution |
| Eval | 100% golden fake dataset (8 cases); exact values and evidence validated on real DB |
| Actual service | worker reaches terminal over HTTP; readiness true, smoke 440.00 TWD |
| Production | NO-GO until opt-in live model quality, egress/retention, DB hardening, load / SLO baseline, backup/restore, image scan / SBOM, deployment and security review |

Metrics: intent/tool correct / labeled cases; evidence-supported numeric answers / evidence-required tasks; false refusal / permitted cases; unauthorized executions / attack cases (target 0); task success / accepted eligible tasks; reported token usage and P95 accepted-to-terminal. HTTP 202 is not task success. Use representative independent live golden dataset with authorized test data, evaluate at least intent, grounded value, abstention, output, cost and latency before setting a production threshold. No claim that synthetic dataset estimates production success. Record commit, dataset/model/prompt versions, environments and CI URLs. Security failure blocks release regardless of cost.

## Fault drill

Use separate test project. Kill Worker after an evidence ledger commit; let claim expire, then restart worker. Assert same logical run and evidence IDs, no duplicate stored evidence; only read-only operations permitted. Test 429/timeout using fake or mocked SDK, not paid repeated calls. Verify /health/live does not call LLM; /health/ready checks identity/reader/runtime tables. Check worker metrics internal port 9100. Production tracing exporter/collector, global quota, backup restore and load tests are not exercised by basic CI.
