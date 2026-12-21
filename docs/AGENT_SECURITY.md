# Agent security design

## Threat boundary

Authenticated API user selects store and date window; JWT establishes identity, fresh DB principal determines scope. Do not accept owner, permissions, raw SQL, tool arguments or role from request or provider. A model plan is untrusted even if Schema-valid. Provider gets only the user question (no business facts); the API input contract explicitly selects authorized scope independently of user phrasing. A conflicting textual store request does not switch the selected store. Fake has a simple injection keyword fixture, not a security filter. Safety does not depend on model refusal.

| Threat | Control |
|---|---|
| Cross-owner thread / Run | owner-filtered lookup; 404 for other owners; composite FK owner/thread |
| Unauthorized store | permission/store check at submit, worker claim, each tool, after query and before final, GET and replay |
| Prompt injection | enum only; no raw SQL or tool parameters from model; trusted fixed SQL + server-derived RLS |
| Model hallucination | money/count/period/evidence rendered deterministically, no LLM prose; insufficient/zero baseline abstains |
| Duplicate POST / worker | owner+key unique, digest conflict 409, advisory lock; fenced checkpoint, unique evidence per period |
| Worker crash | durable queue/checkpoints, lease token, bounded attempts; read-only replay, no exactly-once promise |
| Credential/log exposure | separate roles; no real keys committed; worker JWT not passed; sanitized error codes |
| Abuse | bounded input, per-user queue, deadline/attempts, output budget, two logical periods, no global limiter yet |

## Database roles

- migrator/provision job only: DDL + controlled role creation in local demo; existing role password never rotated automatically. Never give migration credentials to API or worker.
- identity: SELECT identity tables only, no runtime/business access.
- reader: SELECT business only with trusted scope set transaction-local and forced RLS; no arbitrary SQL. Custom GUC is **not** an isolation boundary for unrestricted SQL.
- runtime: SELECT/INSERT conversations, SELECT/INSERT/UPDATE runs/checkpoints, SELECT/INSERT evidence/operations, preference CRUD; no business or identity grants, no DDL/role escalation. Runtime is shared trusted service role and has cross-owner queue access; owner isolation is enforced by fixed application queries and FK, **not** runtime RLS. Production should evaluate separate API/worker roles or database policies and audit.

User question and validated explicit scope persisted for execution; no conversation history broadcast to model. Evidence stored in runtime and read only via owner and fresh store check. Authorization read and query cannot form one cross-role transaction; checks before and after every tool reduce revocation race, GET rechecks current authorization. Not formal linearizable authorization; don't assume this mitigates compromised server credentials.

OpenAI opt-in sends bounded question to external service, with store=false but no promised zero retention; do not send secrets/PII. Configure provider policy, egress, retention and consent before real deployment. No external request in CI. Retention/reaping old runs/evidence, encryption, rate limits, SOC controls, anti-abuse, backup/restore, tenant schema and production audit pipeline are unresolved production gates.
