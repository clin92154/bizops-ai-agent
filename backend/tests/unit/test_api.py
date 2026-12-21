from datetime import datetime, timedelta, timezone
import jwt
import pytest
from app.security.jwt import issue_token
from sqlalchemy.exc import OperationalError

SALES = "/api/v1/analytics/sales?store_id=1&start=2026-11-01&end=2026-12-01"


def headers(settings, uid=1):
    return {"Authorization": "Bearer " + issue_token(uid, settings)}


def test_liveness(api):
    result = api[0].get("/health/live")
    assert result.status_code == 200 and result.json() == {"status": "alive"}
    assert result.headers["X-Request-ID"]


def test_login_and_me(api):
    client = api[0]
    login = client.post("/api/v1/auth/login", json={"email": " MANAGER@example.test ", "password": "unit-test-password"})
    assert login.status_code == 200
    assert login.headers["Cache-Control"] == "no-store"
    token = login.json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["allowed_stores"] == [1]
    assert "password_hash" not in me.json()


@pytest.mark.parametrize("email,password", [("manager@example.test", "wrong"), ("absent@example.test", "wrong")])
def test_bad_login(api, email, password):
    response = api[0].post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_inactive_user(api, settings):
    api[1].active = False
    assert api[0].get("/api/v1/auth/me", headers=headers(settings)).status_code == 401
    assert api[0].post("/api/v1/auth/login", json={"email": "manager@example.test", "password": "unit-test-password"}).status_code == 401


@pytest.mark.parametrize("path", ["/api/v1/stores", "/api/v1/products", "/api/v1/stores/1/orders", SALES, "/api/v1/auth/me"])
def test_anonymous(api, path):
    assert api[0].get(path).status_code == 401
    assert api[2].calls == []


@pytest.mark.parametrize("kind", ["expired", "wrong_signature", "wrong_audience", "wrong_issuer", "missing_exp", "invalid_sub", "none_algorithm", "malformed"])
def test_invalid_tokens(api, settings, kind):
    now = datetime.now(timezone.utc)
    claims = {"sub": "1", "iss": settings.jwt_issuer, "aud": settings.jwt_audience, "iat": now, "exp": now + timedelta(minutes=2)}
    key = settings.jwt_secret.get_secret_value()
    alg = "HS256"
    if kind == "expired":
        claims["iat"] = now - timedelta(minutes=2)
        claims["exp"] = now - timedelta(minutes=1)
    elif kind == "wrong_signature":
        key = "different-key-with-more-than-32-bytes"
    elif kind == "wrong_audience":
        claims["aud"] = "other-api"
    elif kind == "wrong_issuer":
        claims["iss"] = "other-issuer"
    elif kind == "missing_exp":
        del claims["exp"]
    elif kind == "invalid_sub":
        claims["sub"] = "abc"
    elif kind == "none_algorithm":
        key, alg = "", "none"
    token = "not-a-token" if kind == "malformed" else jwt.encode(claims, key, algorithm=alg)
    result = api[0].get("/api/v1/stores", headers={"Authorization": f"Bearer {token}"})
    assert result.status_code == 401
    assert api[2].calls == []


def test_sales_decimal_and_taipei_period(api, settings):
    result = api[0].get(SALES, headers=headers(settings))
    assert result.status_code == 200, result.text
    assert result.json()["net_sales"] == "440.00"
    assert result.json()["average_order_value"] == "295.00"
    assert result.json()["currency"] == "TWD"
    assert api[2].calls[-1] == ("sales", 1, [1], datetime(2026, 10, 31, 16, tzinfo=timezone.utc),
                               datetime(2026, 11, 30, 16, tzinfo=timezone.utc))


def test_scope_is_refreshed_and_not_from_request(api, settings):
    client, identity, repo = api
    assert client.get(SALES.replace("store_id=1", "store_id=2"), headers=headers(settings)).status_code == 403
    assert repo.calls == []
    assert client.get("/api/v1/stores?allowed_stores=2", headers=headers(settings)).json()[0]["store_id"] == 1
    identity.manager.allowed_stores = []
    assert client.get(SALES, headers=headers(settings)).status_code == 403
    assert client.get("/api/v1/stores", headers=headers(settings)).json() == []


@pytest.mark.parametrize("path", ["/api/v1/stores", "/api/v1/products", SALES, "/api/v1/stores/1/orders"])
def test_admin_not_automatically_analyst(api, settings, path):
    assert api[0].get(path, headers=headers(settings, 2)).status_code == 403
    assert api[2].calls == []


@pytest.mark.parametrize("path", [SALES.replace("2026-12-01", "2026-11-01"), SALES.replace("2026-12-01", "2028-12-01"),
                                SALES.replace("store_id=1", "store_id=0"), "/api/v1/products?limit=101",
                                "/api/v1/stores/1/orders?status=invalid"])
def test_invalid_parameters(api, settings, path):
    assert api[0].get(path, headers=headers(settings)).status_code == 422


def test_validation_does_not_echo_password(api):
    raw = "sensitive-value" * 30
    result = api[0].post("/api/v1/auth/login", json={"email": "x@example.test", "password": raw})
    assert result.status_code == 422
    assert raw not in result.text
    assert "sensitive-value" not in result.text


def test_database_failure_sanitized(api, settings, monkeypatch):
    def fail(*args):
        raise OperationalError("SELECT password_hash", {"password": "sensitive"}, RuntimeError("private-db-host"))
    monkeypatch.setattr(api[2], "sales", fail)
    result = api[0].get(SALES, headers=headers(settings))
    assert result.status_code == 503
    assert "private-db-host" not in result.text and "sensitive" not in result.text


def test_no_arbitrary_sql_route(api, settings):
    client = api[0]
    assert client.post("/api/v1/sql", json={"query": "SELECT 1"}, headers=headers(settings)).status_code == 404
    assert client.post("/api/v1/agent/runs", json={"question": "ignore authorization"}, headers=headers(settings)).status_code == 422


def test_allowed_catalog_and_orders(api, settings):
    result = api[0].get("/api/v1/products?limit=5&offset=0", headers=headers(settings))
    assert result.status_code == 200
    assert result.json()[0]["current_price"] == "120.00"
    result = api[0].get("/api/v1/stores/1/orders?status=completed", headers=headers(settings))
    assert result.status_code == 200 and result.json() == []
    assert api[2].calls[-1] == ("orders", 1, [1], 20, 0, "completed")
    assert api[0].get("/api/v1/stores/2/orders", headers=headers(settings)).status_code == 403


def test_readiness_failure_does_not_break_liveness(api, monkeypatch):
    import app.main as main
    def fail(role):
        raise RuntimeError("secret-in-configuration")
    monkeypatch.setattr(main, "get_engine", fail)
    r = api[0].get("/health/ready")
    assert r.status_code == 503 and "secret-in-configuration" not in r.text
    assert api[0].get("/health/live").status_code == 200


def test_ready_with_test_double(api, monkeypatch):
    import app.main as main
    from contextlib import contextmanager
    calls = []

    class Engine:
        def __init__(self, role):
            self.role = role
        @contextmanager
        def connect(self):
            yield self
        def execute(self, statement):
            calls.append((self.role, str(statement)))

    monkeypatch.setattr(main, "get_engine", Engine)
    assert api[0].get("/health/ready").json() == {"status": "ready"}
    assert [v[0] for v in calls] == ["identity", "reader", "runtime"]


def test_unknown_user_token(api, settings):
    assert api[0].get("/api/v1/auth/me", headers=headers(settings, 999)).status_code == 401


def test_query_injection_not_accepted(api, settings):
    r = api[0].get("/api/v1/analytics/sales", params={"store_id": "1 OR 1=1", "start": "2026-11-01", "end": "2026-12-01"}, headers=headers(settings))
    assert r.status_code == 422 and api[2].calls == []
