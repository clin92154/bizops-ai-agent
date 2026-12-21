# Agent Foundation v0.3.0

## Scope and milestones

Extends verified v0.2.0 (fixed SQL, identity, reader role, RLS). The first release is **read-only retail sales and comparable-period changes**; no arbitrary SQL, business mutations, RAG, MCP, autonomous tool loops, billing claims or production deployment. The single-store explicit selection and period are necessary to make ambiguous natural-language requests safe. The LLM classifies and proposes one registered tool; deterministic code renders the facts. Model output is not used for authorization or amounts.

| Step | Implementation |
|---|---|
| M1 Model | Provider protocol; Fake (default); opt-in OpenAI Responses parse, max output, bounded attempts, usage |
| M2 Tool | Typed plan, fixed get_sales, freshly checked principal/store, fixed SQL, Decimal evidence |
| M3 Graph | LangGraph with model/query/render nodes and conditional resume; unknown/abstention |
| M4 Runtime | Durable 202, PostgreSQL queue, lease/fencing, idempotency, evidence, checkpoints, user preferences |
| M5 Eval | Golden labels, real graph/unit and PostgreSQL tests, HTTP worker smoke, metrics/span hooks, CI |
| M6 Hardening | Least-privilege role migration, explicit limits, security and test docs; production acceptance remains gated |

## Structure

```mermaid
flowchart LR
  C[Client] -->|Auth + explicit scope| A[FastAPI API]
  A --> I[Identity repository]
  A --> R[(runtime tables)]
  W[Worker] -->|claim lease| R
  W --> G[LangGraph]
  G -->|bounded question only| L[Fake or OpenAI adapter]
  G --> T[Tool Registry]
  T -->|fresh owner and store scope| I
  T -->|fixed parameterized query| B[Analytics service]
  B -->|reader role and RLS| P[(business schema)]
  G -->|fenced checkpoint and evidence| R
  G --> O[Metrics and optional OTLP]
```

API/worker share application code but run in distinct processes; worker does not receive JWT signing key or migration credentials. LLM receives question only (no identity, store scope, sales rows, tools with DB credentials). Provider default Fake never calls the internet. The model returns enum intent/tool, never arguments; backend supplies selected store and dates. Final text/table and percentages use Decimal and evidence, not model prose.

```mermaid
stateDiagram-v2
  [*] --> pending: durable insert
  pending --> running: claim token + lease
  running --> running: expired lease reclaim
  running --> completed
  running --> insufficient_data
  running --> forbidden
  running --> failed
  running --> timed_out
  pending --> timed_out: deadline
```

## Sequence

```mermaid
sequenceDiagram
  participant C as Client
  participant A as FastAPI
  participant R as PostgreSQL runtime
  participant W as Worker
  participant L as Provider
  participant S as Trusted sales tool
  C->>A: POST conversations
  A->>R: Insert owner-bound thread
  A-->>C: 201 conversation_id
  C->>A: POST agent/runs (JWT + Idempotency-Key + scope)
  A->>A: Fresh principal and store authorization
  A->>R: Transaction: check owner, key, hash, quota, insert
  R-->>A: Commit
  A-->>C: 202 + run_id + Location
  W->>R: FOR UPDATE SKIP LOCKED / claim
  W->>W: Reauthorize owner and store
  W->>L: Classify question using Plan schema
  L-->>W: Allowed enum proposal
  W->>R: Fenced planned checkpoint
  W->>S: Authorize and read fixed sales query
  S-->>W: Scoped Decimal evidence
  W->>R: Atomic tool ledger + evidence, queried checkpoint
  W->>R: Fenced terminal result
  C->>A: GET agent/runs/id
  A->>A: Reauthorize ownership AND current scope
  A->>R: Owner-filtered lookup
  A-->>C: Status + result/evidence
```

## Graph, persistence and memory

- State contains a stage, a validated plan and terminal result. PostgreSQL **application-managed checkpoints** persist `planned` and `queried` stages; use explicit Conditional Edge at START to resume. This is not LangGraph PostgresSaver, not an arbitrary serialized graph and not general-purpose conversational memory.
- Tool ledger/evidence atomic in one transaction. Stable UUIDv5 from run and period. Read-only operation can repeat if process dies after query but before ledger commit; logical stored evidence remains unique. No exactly-once claim about provider calls.
- Pending/expired-running claim uses queue row lock SKIP LOCKED. Claim UUID and lease fence every checkpoint, tool result, token usage and terminal write; old worker cannot publish after expiry. No distributed heartbeat thread: bounded operations, touch before/after; a slow operation may lose lease and be reclaimed. Deadline is wall time from accepted, includes queue wait. Max attempts/deadline sweeper marks expired tasks. A healthy worker must be running to sweep.
- Conversation is owner-bound, can contain many runs; no prior raw question passed into model. Checkpoints are run-scoped. Preferences are explicit user-scoped `summary/table`, persisted across threads, user can clear. Identity model has no tenant entity; no pretend multi-tenant support. Business reads use authoritative database for every new run; within one run replay saved evidence (timestamp included, short run deadline).
- Comparison requires earlier nonoverlapping equally long date windows. Missing observations (no completed orders and no refunds) or zero baseline means undefined growth; otherwise deterministic percentage. Equal-day comparison is not necessarily calendar-month alignment. Source ID, store, timezone, period, currency and as_of present.

## Settings and runtime budgets

| Setting | Default |
|---|---:|
| LLM_PROVIDER | fake |
| agent_deadline_seconds | 120 |
| agent_lease_seconds | 60 |
| agent_max_attempts | 3 |
| agent_model_timeout | 8 seconds per request / remaining deadline |
| agent_model_calls | 2 total reserved attempts per Run (including restart) |
| agent_max_output_tokens | 512 |
| agent_max_total_tokens | 4096 conservative estimated reserve + reported usage check |
| agent_queue_limit | 20 outstanding per user |
| question size | 1000 characters |
| max tools | 2 logical read-only periods |

No SDK retries; only retry transient connection/408/429/5xx with jitter/Retry-After and deadline; quota errors non-retryable. Estimated UTF-8 budget is conservative, not exact token count; failed/ambiguous calls may be billed despite missing usage. Usage is recorded when reported. No distributed RPM/TPM limiter, global owner count, provider cost enforcement or circuit breaker yet. Do not treat these as production quotas. Worker sequential per process; additional workers require DB capacity and external provider limits.

## Observability

Worker internal port 9100 exports bounded status/attempt/usage/tool counters and histograms. Sample `histogram_quantile(0.95, sum by (le) (rate(bizops_agent_run_duration_seconds_bucket[5m])))`. Counts are best-effort process metrics (crash window between commit and metric); authoritative terminal states in DB. Structured logs contain run ID/status/attempt or exception class only. Optional `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` config uses OTLP HTTP exporter: spans agent.run, agent.classify, agent.get_sales; no prompt/raw exception, SQL parameters, tokens or personal attributes attached. Trace propagation from HTTP to worker and a production collector are future work.

## Official references
- [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [LangGraph graph API](https://docs.langchain.com/oss/python/langgraph/use-graph-api)
- [PostgreSQL SELECT / SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html)
- [OpenTelemetry Python instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/)
