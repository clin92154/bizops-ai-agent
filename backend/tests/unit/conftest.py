import pytest
from app.core.config import Settings, get_settings
from app.main import app
from app.modules.identity.dependencies import get_identity_repository
from app.modules.identity.repository import Credential
from app.modules.identity.schemas import Principal
from app.modules.analytics.dependencies import get_analytics_repository
from app.security.password import hash_password
from app.modules.agent.router import runtime_repository
from fastapi.testclient import TestClient
from decimal import Decimal


@pytest.fixture
def settings():
    # Test-only values; never used in deployment.
    return Settings(identity_db_password="test-only", reader_db_password="test-only",
                    jwt_secret="unit-test-only-secret-not-for-deployment-12345")


@pytest.fixture(scope="session")
def hashed():
    return hash_password("unit-test-password")


@pytest.fixture
def manager():
    return Principal(user_id=1, email="manager@example.test", roles=["store_manager"],
                     permissions=["stores:read", "products:read", "orders:read", "sales:read"], allowed_stores=[1])


class FakeIdentityRepository:
    def __init__(self, manager, hashed):
        self.manager = manager
        self.hashed = hashed
        self.active = True

    def credential(self, email):
        return Credential(1, self.hashed, self.active) if email == self.manager.email else None

    def principal(self, uid):
        if uid == 1 and self.active:
            return self.manager
        if uid == 2:
            return Principal(user_id=2, email="admin@example.test", roles=["admin"], permissions=[], allowed_stores=[])
        return None


class FakeAnalyticsRepository:
    def __init__(self):
        self.calls = []

    def stores(self, ids):
        self.calls.append(("stores", ids))
        return [{"store_id": i, "store_name": f"Store {i}", "region": "North"} for i in ids]

    def products(self, ids, limit, offset):
        self.calls.append(("products", ids, limit, offset))
        return [{"product_id": 1, "product_name": "Coffee", "category": "Beverage", "current_price": Decimal("120.00")}]

    def orders(self, store_id, ids, limit, offset, status):
        self.calls.append(("orders", store_id, ids, limit, offset, status))
        return []

    def sales(self, store_id, ids, start, end):
        self.calls.append(("sales", store_id, ids, start, end))
        return {"gross_sales": Decimal("600"), "discount": Decimal("10"),
                "refunds": Decimal("150"), "order_count": 2}


@pytest.fixture
def api(settings, manager, hashed):
    identity = FakeIdentityRepository(manager, hashed)
    analytics = FakeAnalyticsRepository()
    app.dependency_overrides = {get_settings: lambda: settings, get_identity_repository: lambda: identity,
                                get_analytics_repository: lambda: analytics,
                                runtime_repository: lambda: None}
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            yield client, identity, analytics
    finally:
        app.dependency_overrides.clear()
