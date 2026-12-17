# Product Requirements Document — BizOps AI

Version: 1.0 candidate | Status: Proposed | Date: 2026-12-15

## 1. Objective and scope

Enable managers and analysts of a simulated multi-store retail business to ask natural-language questions about sales, inventory and business policies. Return scoped, traceable analysis rather than unverified generated numbers. The MVP is decision support, not autonomous ERP operation. Use synthetic data only.

## 2. Personas and authorization

| Persona | Intended scope |
|---|---|
| Store manager | Assigned stores; aggregated sales and inventory |
| Business analyst | Explicitly assigned stores; cross-store comparison if granted |
| System admin | User, role and tool configuration; business data access is separately granted |

Default deny. Identity and store scope are server-derived, not model-provided. Separate operational administration from data access.

## 3. Functional requirements

P0 = MVP gate; P1 = next increment; P2 = deferred. IDs below supersede earlier informal numbering.

| ID | Priority | Requirement | Acceptance condition |
|---|---|---|---|
| FR-01 | P0 | Natural-language sales/order analytics | Valid question yields authorized SQL result and period, units, source |
| FR-02 | P0 | RAG for policy and reports | Authorized, relevant snippets with document/version references; abstain if insufficient |
| FR-03 | P0 | Controlled agent workflow | Route to one or more tools; bounded loops; terminal success/partial/error |
| FR-04 | P0 | MCP integration | Discover and invoke allowlisted read-only inventory tools with validated parameters and scope |
| FR-05 | P0 | Revenue/stockout analysis | Distinguish facts, assumptions, estimates and recommendations; deterministic math |
| FR-06 | P1 | Visualization | Render chart from typed numeric data, not invented model points |
| FR-07 | P1 | Conversation and resumable state | Authorized thread lookup and durable checkpoints; no cross-user history |
| FR-08 | P1 | Reports | Export an evidence-linked analysis report |
| FR-09 | P0 | Minimum observability | Record run ID, node/tool timing, status, model usage and errors; redact secrets |
| FR-10 | P0 | Evaluation | Repeatable held-out question suite with versioned fixtures and metrics |
| FR-11 | P0 | Authentication and authorization | Reject anonymous, expired and unauthorized requests; test store isolation across all sources |
| FR-12 | P2 | Improvement tracking | Deferred; no purchasing, restocking or write-back in MVP |

Minimal checkpointing for workflow reliability belongs to P0 architecture; richer multi-turn UX is P1.

## 4. Use cases

| ID | Request | Data sources / outcome |
|---|---|---|
| UC-01 | What is Taipei store revenue this month? | SQL; precise date range, currency, revenue definition |
| UC-02 | What is our replenishment policy? | RAG; cite applicable policy version |
| UC-03 | How much stock is available for SKU A? | MCP to mock ERP; quantity and as-of timestamp |
| UC-04 | Why did revenue fall? Could stockouts be related? | SQL + MCP + RAG as needed; compare equivalent periods, show facts and uncertain hypotheses |
| UC-05 | Show another store's data without permission | Deny without revealing protected records |
| UC-06 | Inventory service times out | Return supported partial results; clearly indicate unavailable or stale evidence |

Revenue MVP definition: net completed sales after discounts and recorded refunds (subject to Unit 02 schema review), TWD, Asia/Taipei business dates. Compare equivalent elapsed periods or explicitly label full-period comparisons. No causal assertion from stockout correlation alone. Stockout lost-sales estimates disclose assumptions, price basis, substitution and demand uncertainty.

## 5. Non-functional requirements and release gates

| ID | Gate / measurement |
|---|---|
| NFR-01 Accuracy | Target >=90% SQL execution-result accuracy on 50 held-out eligible questions with reference results; report denominator, failures and version |
| NFR-02 Retrieval | Measure Recall@5 and citation validity on labeled retrieval cases; set numerical threshold after baseline |
| NFR-03 Security | All defined unauthorized-access and write-attempt tests denied; no secrets in client or model context |
| NFR-04 Reliability | Explicit per-call timeout, global deadline and retry/tool/model budgets; partial responses tested |
| NFR-05 Performance | Measure P50/P95 end-to-end latency by task class and concurrency; target set after baseline |
| NFR-06 Cost | Record model/token usage and estimated cost when known; configurable budget |
| NFR-07 Reproducibility | Clean Docker Compose setup, seeded fixtures, migration and CI tests |
| NFR-08 Auditability | Evidence IDs, source, query time, period, and outcome linked to run; sensitive fields redacted |

All values are targets, not measured results. No SLA/HA promise. MVP sign-off requires implementation, test evidence and review.

## 6. Exclusions and dependencies

No production customer records, personal identifiers, autonomous writes, model training, multi-agent swarm, GraphRAG, real ERP credentials or multi-cloud/Kubernetes deployment. Requires a supported LLM provider and synthetic ERP/POS fixtures. Cloud demo is optional after local validation.

## 7. Open decisions for Unit 02

Finalize data model, refund semantics, inventory temporal granularity, role matrix, analytics views, API contracts, DB migrations and synthetic dataset. Confirm model and embedding versions later; do not bake credentials into repository.
