"""Real PostgreSQL integration tests. Only opt in against seeded disposable test DB."""
import os
from decimal import Decimal
import pytest
import httpx
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import get_settings
from app.core.database import get_engine
from app.modules.analytics.repository import AnalyticsRepository

pytestmark = [pytest.mark.postgres, pytest.mark.skipif(os.environ.get("RUN_PG_TESTS") != "1", reason="requires Compose PostgreSQL test environment")]


@pytest.fixture(scope="module", autouse=True)
def safety_guard():
    if get_settings().app_env != "test" or get_settings().db_name != "bizops_test":
        pytest.fail("Integration tests require APP_ENV=test and DB_NAME=bizops_test")


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def login(client, role):
    r = client.post("/api/v1/auth/login", json={"email": f"{role}@example.test", "password": os.environ["DEMO_PASSWORD"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


@pytest.fixture(scope="module")
def store_ids(client):
    stores = client.get("/api/v1/stores", headers=login(client, "analyst"))
    assert stores.status_code == 200, stores.text
    mapping = {s["store_name"]: s["store_id"] for s in stores.json()}
    return mapping["台北"], mapping["桃園"]


def test_seeded_sales_and_scope(client, store_ids):
    taipei, taoyuan = store_ids
    auth = login(client, "manager")
    assert client.get("/api/v1/stores", headers=auth).json() == [{"store_id": taipei, "store_name": "台北", "region": "北部"}]
    url = "/api/v1/analytics/sales"
    params = {"store_id": taipei, "start": "2026-11-01", "end": "2026-12-01"}
    r = client.get(url, params=params, headers=auth)
    assert r.status_code == 200, r.text
    data = r.json()
    assert {k: Decimal(data[k]) for k in ("gross_sales", "discount", "refunds", "net_sales", "average_order_value")} == {
        "gross_sales": Decimal(600), "discount": Decimal(10), "refunds": Decimal(150), "net_sales": Decimal(440), "average_order_value": Decimal(295)}
    assert data["order_count"] == 2
    params["store_id"] = taoyuan
    assert client.get(url, params=params, headers=auth).status_code == 403
    assert Decimal(client.get(url, params=params, headers=login(client, "analyst")).json()["net_sales"]) == Decimal(900)
    assert client.get(url, params=params, headers=login(client, "admin")).status_code == 403


def test_catalog_orders(client, store_ids):
    taipei, taoyuan = store_ids
    auth = login(client, "manager")
    assert len(client.get("/api/v1/products", headers=auth).json()) == 2
    result = client.get(f"/api/v1/stores/{taipei}/orders", params={"status": "pending"}, headers=auth)
    assert result.status_code == 200 and len(result.json()) == 1
    assert client.get(f"/api/v1/stores/{taoyuan}/orders", headers=auth).status_code == 403


def test_rls_without_where_and_child_tables(store_ids):
    taipei, taoyuan = store_ids
    engine = get_engine("reader")
    repo = AnalyticsRepository(engine)
    with repo.scoped([taipei]) as conn:
        pid = conn.scalar(text("SELECT pg_backend_pid()"))
        assert conn.scalars(text("SELECT store_id FROM business.stores")).all() == [taipei]
        assert set(conn.scalars(text("SELECT store_id FROM business.orders")).all()) == {taipei}
        assert conn.scalar(text("SELECT COUNT(*) FROM business.order_items")) == 7
        assert conn.scalar(text("SELECT COUNT(*) FROM business.refunds")) == 4
        assert conn.scalar(text("SELECT COUNT(*) FROM business.orders WHERE store_id = :id"), {"id": taoyuan}) == 0
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT pg_backend_pid()")) == pid  # sequential pool reuse
        for table in ("stores", "orders", "order_items", "refunds"):
            assert conn.scalar(text(f"SELECT COUNT(*) FROM business.{table}")) == 0
    with repo.scoped([taoyuan]) as conn:
        assert set(conn.scalars(text("SELECT store_id FROM business.orders")).all()) == {taoyuan}
        assert conn.scalar(text("SELECT COUNT(*) FROM business.order_items")) == 1
        assert conn.scalar(text("SELECT COUNT(*) FROM business.refunds")) == 0


@pytest.mark.parametrize("kind,statement", [("reader", "SELECT password_hash FROM identity.users"),
                                            ("reader", "DELETE FROM business.orders WHERE false"),
                                            ("identity", "SELECT * FROM business.orders"),
                                            ("identity", "UPDATE identity.users SET is_active=false WHERE false")])
def test_database_role_denials(kind, statement):
    # WHERE false ensures no rows are modified even under incorrect grants.
    with pytest.raises(DBAPIError) as err:
        with get_engine(kind).begin() as conn:
            conn.execute(text(statement))
    assert getattr(err.value.orig, "sqlstate", None) == "42501"


def test_live_container_http(store_ids):
    with httpx.Client(base_url=os.environ.get("TEST_BASE_URL", "http://backend:8000"), timeout=15, trust_env=False) as live:
        assert live.get("/health/live").json() == {"status": "alive"}
        assert live.get("/health/ready").json() == {"status": "ready"}
        auth = login(live, "manager")
        result = live.get("/api/v1/stores", headers=auth)
        assert result.status_code == 200 and result.json()[0]["store_id"] == store_ids[0]
