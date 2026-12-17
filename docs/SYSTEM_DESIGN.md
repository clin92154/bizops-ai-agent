# Software Architecture / System Design — BizOps AI

> Milestone 01 historical target architecture. For the implemented M02 subset and deviations, see [Backend Design](BACKEND_DESIGN.md), [Database Design](DATABASE_DESIGN.md), and [Security Design](SECURITY_DESIGN.md).

Version 1.0 candidate | Proposed | 2026-12-15 | Design only

## 1. Drivers and constraints

Individual portfolio project, initial four-week MVP planning assumption, synthetic multi-store retail data, limited infrastructure complexity. Optimize trustworthy read-only analytics, clear modules, testability and traceability rather than maximum autonomy. The requirements and test gates are in [PRD](PRD.md).

## 2. Architecture views

Use C4-style context, container and backend component views plus deployment and dynamic sequence diagrams. See [renderable architecture index](architecture/README.md). C4 container means logical application/data store, not a Docker instance. Code/class view is optional; add when interfaces stabilize.

## 3. Logical architecture and boundaries

| Unit | Technology | Responsibility |
|---|---|---|
| Web application | React + TypeScript | Chat, charts, evidence, error/partial state |
| Backend | FastAPI modular monolith | API, identity, business logic, policy enforcement, agent runtime |
| Orchestrator | LangGraph | Intent, routing, execution, verification, bounded termination |
| SQL module | SQL parser, parameterized executor | Approved analytics views, query limits, deterministic results |
| Retrieval module | LangChain components + pgvector | Authorized document retrieval, citations |
| Tool module | MCP client | Discovery, allowlist, validation, scoped calls |
| MCP server | Python | Authenticated read-only tool adapter to mock ERP/POS |
| Data platform | PostgreSQL + pgvector | Business read model, documents/chunks, application state, audit |
| LLM adapter | Provider SDK via common interface | Structured requests/results, timeouts, usage; provider differences tested |

Backend modules communicate in-process through explicit interfaces. MCP server is separate by design, not a protocol mandate. Mock ERP/POS is a separately scoped simulated dependency; SQL uses a seeded analytical read model. For MVP, synchronize fixtures by dataset version and record source timestamps; continuous ingestion deferred.

## 4. Data and state design

Proposed logical domains: stores, products, orders, order items, refunds (if applicable), stock snapshots/stockout events; users, roles and store grants; documents/chunks/embeddings/ACL; conversations, runs, evidence, checkpoints, audit records. Actual ERD, data types, keys and migrations are Unit 02 deliverables. Separate business, knowledge and runtime schemas/roles; shared instance is not shared unrestricted access.

Store session and checkpoint outside backend replica memory. Authorize thread ID for every read/resume. Concurrent updates use transactional/version control, and resumed operations must be idempotent or reconciled. Checkpoints are not external-system backups. Store only required state; retention and deletion policy to be finalized.

## 5. Agent execution contract

1. Authenticate request and derive authorized store scope; validate session ownership.
2. Normalize dates, clarify ambiguous metric or scope; produce typed intent/plan.
3. Select allowed tools (SQL, RAG, MCP) through conditional edges. Execute authorized operations with deadlines and resource limits.
4. Record evidence IDs, data provenance, units, timestamp, period and status; compute numbers with SQL/Python Decimal rather than LLM arithmetic.
5. Validate evidence and output. If missing, retry only within remaining budget and only when safe. Otherwise return partial result or explicit insufficient-evidence response.
6. Persist authorized run and audit metadata; stream validated output or return a structured result.

State concept: run_id, thread_id, question, validated_scope_ref, intent, plan, evidence_refs, errors, attempts, remaining_budget, result. Scope is server-controlled and cannot be overwritten by model output. Do not put bearer tokens or database credentials into model context/checkpoints.

## 6. Interfaces (proposed, not implemented)

| Interface | Contract |
|---|---|
| POST /api/v1/analysis | question, optional thread_id; derive identity from validated credentials; returns run_id, status and result or accepted run |
| GET /api/v1/runs/{run_id} | Authorized status/result lookup |
| GET /api/v1/runs/{run_id}/events | Optional SSE stream; authorize and redact events |
| GET /health/live, /health/ready | Liveness and readiness; no secrets |
| MCP get_inventory | SKU, store and as-of constraints; server validates authenticated scope; quantity and timestamp |
| MCP get_stockout_history | SKU/store/period; bounded authorized history |

Response concept: status (success/partial/error), run_id, facts, estimates (formula and assumptions), hypotheses, recommendations, evidence_refs, warnings. Structured output is schema validation, not factual validation. Exact HTTP statuses and schemas defined in Unit 02.

## 7. Security and trust boundaries

- Verify JWT signature, issuer, audience, expiry and configured algorithms; use short-lived credentials. Do not blindly forward user tokens to tools or LLM. Use scoped service credentials/delegation appropriate to target audience, enforce user scope independently on MCP server.
- RBAC for operations; store grants/RLS for rows; document ACL for retrieval; apply equivalent authorization to historical caches, runs and evidence. Admin permissions are not automatic data access.
- SQL guard parses AST (single permitted read query), rejects writes, multi-statements, unapproved schemas/tables/functions and dangerous constructs. Scope enforced independently in DB; validated parameter binding, statement timeout, bounded rows and resource limits. Review views for RLS behavior; non-owner, non-superuser and no BYPASSRLS roles. Prevent pooled-connection scope leakage using trusted transaction-scoped context. Test adversarial SQL, including functions and scope escape attempts; parser alone not a sandbox.
- Treat user text, retrieved docs and tool outputs as untrusted data; cannot change authorization or allowed tools. Minimize and redact data sent to provider. Never expose raw secrets, hidden prompts or unrestricted logs to users.
- Read-only business operations; app role may write its own state/audit via distinct connection/permissions. Do not expose DB/MCP ports publicly; least privilege and encrypted external connections. High-risk actions remain out of scope.

## 8. Reliability and operations

Initial implementation: per-dependency timeout, total run deadline, bounded retry with exponential backoff/jitter for transient safe operations, cancellation where supported, structured errors. Centralize retry budgets to avoid multiplying retries across layers. Never retry denied requests. Cache fallback only when scope and freshness permit, label as-of time. Circuit breaker and job queue deferred until need demonstrated. If ingestion saturates resources, profile first; isolate worker if evidence supports it.

Observability: request/run/trace ID, node/tool duration, errors, model calls/tokens, cost estimate, SQL timing and result size; avoid sensitive payload logs. Measure P50/P95 and resource saturation, not just mean. SLOs proposed after baseline; no SLA promised.

## 9. Deployment

Local Docker Compose; optional single Linux VM in one cloud. Nginx serves React files and proxies /api; HTTPS on 443 for public demo. Internal backend 8000, MCP 8001, database 5432 are illustrative ports, not publicly published. Restricted admin channel. Persistent database volume plus separate tested backups; volume is not backup. Secrets via runtime environment or secret manager, not source. Pin versions and automate migrations, lint, tests and image build via GitHub Actions; deploy only after gates pass. Single VM is not HA.

## 10. Verification and architecture evolution

Unit tests for SQL guards, permissions, KPI calculations, output schemas; integration tests with PostgreSQL/RLS, mock MCP and provider stub; held-out evaluation suite with reference query results and citations; failure injection for timeout, invalid tool payload, missing evidence, cross-store access and retries. Run actual provider evaluation separately, record model/date/config and costs. Document actual metrics before CV claims.

Scale by measuring request rate, LLM calls/tokens, connection pool, DB CPU/I/O, vector search and provider quota. Stateless replicas with shared state can scale backend but not magically remove database or provider bottlenecks. Consider ingestion worker, managed DB, independent vector service or Kubernetes only when measured needs justify them.

## 11. Decisions and open issues

See [ADR index](adr/README.md). All eight decisions are proposed baseline, not validated results. Unit 02 finalizes ERD, access matrix, KPI semantics and API. Unit 03–05 validate agent, retrieval, security and deployment. No code or live service in M01.

## References

- [C4 model](https://c4model.com/)
- [AWS architectural decision records](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/introduction.html)
- [MCP documentation](https://modelcontextprotocol.io/)
- [LangChain and LangGraph documentation](https://docs.langchain.com/)
- [PostgreSQL documentation](https://www.postgresql.org/docs/)
- [pgvector project](https://github.com/pgvector/pgvector)
