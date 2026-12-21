# API Design — Milestone 02

Version 0.2.0 | REST JSON over local HTTP for development; production HTTPS required. [OpenAPI 3.x snapshot](openapi.json) generated from running FastAPI application object. Interactive `/docs` and `/redoc` are enabled for local development.

## 1. API surface (implemented)

| Method | Path | Authorization | Input | Output |
|---|---|---|---|---|
| POST | `/api/v1/auth/login` | public | JSON email, password | 200 access_token, token_type, expires_in |
| GET | `/api/v1/auth/me` | valid token, active user | Bearer header | 200 principal, permissions, allowed_stores |
| GET | `/api/v1/stores` | stores:read | none | 200 list, scoped by RLS |
| GET | `/api/v1/products` | products:read | limit 1–100 (20), offset 0–10000 (0) | 200 global catalog |
| GET | `/api/v1/stores/{store_id}/orders` | orders:read + store scope | optional status, limit, offset | 200 ordered list |
| GET | `/api/v1/analytics/sales` | sales:read + store scope | store_id, start, end (ISO dates) | 200 SalesRead |
| GET | `/health/live` | public | none | 200 alive |
| GET | `/health/ready` | public | none | 200 ready or 503 |

IDs are positive signed BIGINT. Status enum: pending/completed/cancelled. Pagination uses deterministic ordering; cursor pagination is future work. Unknown extra query parameters do not modify trusted authorization context. Product catalog is global, not store-specific. Store list is intended for small demo scope and is not paginated. User permissions are checked from server-side DB on each authenticated request.

## 2. Login and authentication

```http
POST /api/v1/auth/login
Content-Type: application/json

{"email":"manager@example.test","password":"<local DEMO_PASSWORD>"}
```

```json
{"access_token":"<signed JWT>","token_type":"bearer","expires_in":900}
```

Use `Authorization: Bearer <access_token>` on protected routes. This is a local first-party login protocol, not an OAuth authorization server. Access token expires in 15 minutes by default. Refresh, logout revocation, SSO and MFA are deferred. Swagger's Authorize field expects the token without the `Bearer` prefix.

## 3. Sales request/response example

```http
GET /api/v1/analytics/sales?store_id=1&start=2026-11-01&end=2026-12-01
Authorization: Bearer <access_token>
```

Assuming store_id 1 is Taipei in a freshly seeded DB, expected result (fixture, not live PG evidence):

```json
{
  "store_id": 1,
  "start": "2026-11-01",
  "end": "2026-12-01",
  "timezone": "Asia/Taipei",
  "currency": "TWD",
  "gross_sales": "600.00",
  "discount": "10.00",
  "sales_before_refunds": "590.00",
  "refunds": "150.00",
  "net_sales": "440.00",
  "order_count": 2,
  "average_order_value": "295.00"
}
```

`end` is exclusive. Decimal fields are JSON strings to avoid binary floating-point errors. Empty order sets have null AOV; refunds in the window may produce negative net sales. Client should read actual store IDs from `/stores`, not hard-code them.

## 4. Error contract

```json
{"error":{"code":"FORBIDDEN","message":"Access denied","request_id":"<generated id>"}}
```

| Status | Code | Meaning |
|---|---|---|
| 401 | UNAUTHORIZED | missing, expired, invalid token; inactive account; invalid login |
| 403 | FORBIDDEN | permission or store scope denied |
| 404 | HTTP_404 | no route/resource |
| 405 | HTTP_405 | method not allowed |
| 422 | VALIDATION_ERROR / INVALID_PERIOD | invalid typed fields or period |
| 503 | DATABASE_UNAVAILABLE / NOT_READY | DB operation or health check unavailable |
| 500 | INTERNAL_ERROR | unexpected failure; sanitized response |

API responses include `X-Request-ID` and `Cache-Control: no-store`. 401 includes `WWW-Authenticate: Bearer`. No raw exception, token, password, or request body is returned in validation errors. Middleware records route template, status and duration; Uvicorn access log is disabled in provided Compose image. DB pool timeout, connect timeout, statement timeout and lock timeout are finite. This does not constitute a complete production tracing or rate-limiting system.

## 5. Future API contract (not registered yet)

| Planned route | Contract | Milestone |
|---|---|---|
| POST /api/v1/conversations | create authorized conversation | 03 |
| POST /api/v1/agent/runs | 202 + run_id after durable enqueue | 03 |
| GET /api/v1/agent/runs/{id} | owner-scoped status/result | 03 |
| GET /api/v1/agent/runs/{id}/events | SSE with authorization and durable event recovery | 03/05 |
| POST /api/v1/knowledge/documents | authorized ingestion | 04 |

Use explicit idempotency keys and persisted request fingerprints for retried run creation. SSE alone does not guarantee persistence or continuation on disconnect. MVP may implement a synchronous run before durable execution. Do not expose arbitrary SQL as a public endpoint.

References: [FastAPI routing](https://fastapi.tiangolo.com/tutorial/bigger-applications/), [Pydantic](https://docs.pydantic.dev/), [HTTP semantics RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html), [OpenAPI](https://spec.openapis.org/oas/latest.html).

## v0.3.0 Agent routes (supersedes future agent placeholders above)

All authenticated; sales:read required. Public errors use existing error envelope. No raw SQL or arbitrary tool endpoint.

| Method/path (prefix /api/v1) | Contract |
|---|---|
| POST /conversations | 201 owner-bound conversation ID |
| POST /agent/runs | 202 durable Run + Location; Idempotency-Key required, 1–128 safe characters. Same owner/key/payload returns existing run; differing payload 409. Explicit scope required. Queue limit 429. |
| GET /agent/runs/{run_id} | 200 status and terminal result; owner mismatch 404; revoked permission/store 403 |
| GET /agent/preferences | 200 own report_format (summary default) |
| PUT /agent/preferences | 200 explicit summary/table preference |
| DELETE /agent/preferences | 204 resets preference |

Payload:
```json
{"conversation_id":"00000000-0000-0000-0000-000000000001","question":"台北營收","store_id":1,"start":"2026-11-01","end":"2026-12-01"}
```

Optional compare_start and compare_end both required for comparable periods (equal length, earlier, nonoverlap). End exclusive Asia/Taipei. Unknown questions and missing evidence produce insufficient_data, not fabricated values. Result includes evidence ID, source, timestamp, store, period, TWD, amounts as decimal strings. 202 is acceptance not completion. API never exposes internal lease token, raw provider output, other users' data or credentials. See [design](AGENT_DESIGN.md).
