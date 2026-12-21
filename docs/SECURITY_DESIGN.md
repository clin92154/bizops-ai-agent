# Security Design — Milestone 02

Version 0.2.0 | Local development foundation, not production certified. Security requires a passing PostgreSQL/CI gate and deployment review. No LLM or MCP runtime yet.

## 1. Trust boundaries and threat model

```mermaid
flowchart TD
    C[Untrusted browser or API client] -->|Bearer JWT and typed inputs| R[FastAPI Router]
    R --> A[JWT verification and active account check]
    A --> I[(Identity DB role: SELECT)]
    A --> S[Service: permission and trusted store scope]
    S --> Q[Fixed query repository]
    Q -->|bound parameters and transaction local scope| B[(Business DB role: SELECT + RLS)]
    M[Local one-shot migrator and seed] -->|separate owner credentials| D[(PostgreSQL)]
    B --> D
    I --> D
```

Threats: forged or expired token, IDOR/cross-store access, SQL injection, data leak through errors/logs, pool scope leakage, database role privilege abuse, leaked credentials, future prompt injection. Client values and future LLM output are untrusted. Runtime identity and analytics roles are mutually isolated at schema/table privilege level. Both can read only; the local migrator/seed account is privileged, never injected into Backend.

## 2. Authentication

- Argon2id password hashes with random salt and configured cost; no plaintext stored. Invalid user/password returns the same 401; unknown-user verification uses a dummy hash. This is not a full timing-attack guarantee.
- HS256 access JWT (development monolith), secret >=32 bytes, allowlisted algorithm, required `sub/iss/aud/iat/exp`; subject must be positive signed BIGINT. Issuer/audience and lifetime checked.
- `sub` identifies account; permissions and store membership are looked up on every protected request. No roles trusted from JWT claims or request body.
- No refresh token, server-side token revocation, MFA, rate limiting, account lockout, password reset or OIDC provider yet. Disabling an account or changing grants is checked on subsequent authenticated requests; in-flight requests are not retroactively revoked. Bearer tokens still valid until expiry unless account disabled or key changed.
- Production: HTTPS, secure browser token strategy with CSRF controls if cookies used, IdP/SSO or vetted token lifecycle, login rate limit and monitoring, key rotation, restrict docs. Never place JWT in URL or persist long-lived secrets in LocalStorage.

## 3. Authorization matrix (seeded roles)

| Permission | manager | analyst | admin |
|---|---|---|---|
| stores:read | yes, Taipei only | yes, Taipei + Taoyuan | no |
| products:read | yes, global catalog | yes, global catalog | no |
| orders:read | own store | assigned stores | no |
| sales:read | own store | assigned stores | no |
| account administration | not implemented | not implemented | reserved; no route |

Role assignments determine operation permission; `user_store_access` determines resource scope. API cannot grant roles or modify business data. Admin is intentionally not given implicit business access. Seed data only, manager and analyst share one explicitly generated local demo password; do not use those accounts in production.

## 4. PostgreSQL least privilege

| Role | Source / privilege | Forbidden |
|---|---|---|
| bizops_migrator | local PG owner/superuser created by official image; one-shot migration/seed only | not available to Backend |
| bizops_identity | login, NOINHERIT, NOBYPASSRLS; USAGE identity; SELECT 6 identity tables | write, business schema, runtime/knowledge |
| bizops_reader | login, NOINHERIT, NOBYPASSRLS; USAGE business; SELECT 5 business tables | write, identity schema, runtime/knowledge |

Init script provisions roles with independent passwords, removes PUBLIC CREATE on public schema and database TEMP/CONNECT privileges, then grants CONNECT to runtime roles. Initial migration explicitly grants access; do not introduce broad future default grants. Deploying to a managed DB requires separate role provisioning and security review; no production superuser application account.

## 5. RLS and the trusted-query boundary

RLS enabled and forced on stores, orders, order_items and refunds. Parent tables filter by authorized store IDs; child tables use an EXISTS query against scoped orders. Product catalog intentionally global. Missing or empty transaction scope yields no store rows. Table owner (unless forced), superuser and BYPASSRLS can bypass RLS, so use only non-owner runtime role.

Repository code starts a short read-only transaction and sets `set_config('bizops.store_ids', :scope, true)` using validated server-derived integer IDs. The fixed query runs within that same transaction. Transaction end resets the local scope before pooled connection reuse.

**Critical boundary:** custom PostgreSQL GUC is mutable by the connected role. It is a defense against accidental missing filters in *controlled SQL*, not an independent boundary against arbitrary SQL or compromised runtime credentials. Anyone able to run arbitrary SQL as `bizops_reader` could set another store scope. No arbitrary SQL/LLM route is registered. Never give the LLM direct connection access. Parameter binding only protects values, not arbitrary SQL structure. Before enabling Text-to-SQL, design a constrained query AST/compiler or stronger DB identity separation, verify allowlisted tables/columns/functions and deny GUC mutation and unsupported constructs; re-test all access paths including views (`security_invoker`), subqueries, functions and pooled connections. Do not represent RLS as absolute protection.

## 6. Operational controls

- `.env` generated with random secrets; `.env.example` blank; ignored by Git and Docker build. Role passwords not included in image. Secrets in Compose env are local development only; production use secret manager, workload identity and network/TLS isolation.
- Bind Backend to 127.0.0.1, no published DB port. Non-root backend image. Compose network is shared, not a hardened trust boundary; host administrator can access container secrets.
- Log only request ID, route template, duration/status, sanitized error type. No raw SQL parameters, passwords or tokens. No complete security audit log yet.
- If leaked: revoke/rotate, update runtime credentials, investigate usage, then clean Git history. `.gitignore` alone is insufficient. Existing DB role passwords are not changed by editing .env because init script runs only on empty data volumes. Do not delete a valuable volume to rotate secrets.
- Runtime role pool default per worker: (3+2) × 2 pools = max 10 connections; multiplied by workers and replicas plus admin/migration/CI. Tune using measurements and reserve capacity.

## 7. Security tests and open gates

See [Test Plan](TEST_PLAN.md) and [Test Report](TEST_REPORT.md). Local fake-dependency tests cover JWT, inactive users, permission checks, sanitized errors, invalid params and no arbitrary SQL endpoint. Actual role denials, RLS child tables, pool reuse and live HTTP are coded but not executed here. Prompt injection, RAG ACL, MCP tool authorization, durable run ownership and rate limiting are future gates. NO-GO for production.

References: [OWASP Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [JWT RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html), [OAuth security RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html), [PostgreSQL RLS](https://www.postgresql.org/docs/16/ddl-rowsecurity.html), [runtime configuration functions](https://www.postgresql.org/docs/16/functions-admin.html).

## v0.3 Agent extension
[Agent Security](AGENT_SECURITY.md) supplements Unit 02 identity/reader roles with separate runtime role, owner-bound runs, strict plan, backend-scoped fixed tools, fresh authorization, fenced checkpoints, redacted telemetry and remaining production gates. No arbitrary SQL.
