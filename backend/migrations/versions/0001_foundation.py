"""Initial schemas, identities, constraints, indexes and least-privilege RLS.

Role passwords and LOGIN role provisioning are intentionally outside migration.
Requires bizops_migrator (local DB owner), bizops_identity and bizops_reader.
"""
from alembic import op

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    for schema in ("business", "identity", "knowledge", "runtime"):
        op.execute(f"CREATE SCHEMA {schema}")
        op.execute(f"REVOKE ALL ON SCHEMA {schema} FROM PUBLIC")
    op.execute("""CREATE TABLE business.stores (
        store_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        store_name VARCHAR(100) NOT NULL, region VARCHAR(50) NOT NULL)""")
    op.execute("""CREATE TABLE business.products (
        product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        product_name VARCHAR(200) NOT NULL, category VARCHAR(100) NOT NULL,
        current_price NUMERIC(12,2) NOT NULL CONSTRAINT ck_product_price CHECK (current_price >= 0))""")
    op.execute("""CREATE TABLE business.orders (
        order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        store_id BIGINT NOT NULL REFERENCES business.stores(store_id),
        ordered_at TIMESTAMPTZ NOT NULL,
        status VARCHAR(20) NOT NULL CONSTRAINT ck_order_status CHECK (status IN ('pending','completed','cancelled')))""")
    op.execute("""CREATE TABLE business.order_items (
        order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        order_id BIGINT NOT NULL REFERENCES business.orders(order_id),
        product_id BIGINT NOT NULL REFERENCES business.products(product_id),
        quantity INTEGER NOT NULL CONSTRAINT ck_item_quantity CHECK (quantity > 0),
        unit_price NUMERIC(12,2) NOT NULL CONSTRAINT ck_item_price CHECK (unit_price >= 0),
        discount_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
        CONSTRAINT ck_item_discount CHECK (discount_amount >= 0 AND discount_amount <= quantity * unit_price))""")
    op.execute("""CREATE TABLE business.refunds (
        refund_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        order_id BIGINT NOT NULL REFERENCES business.orders(order_id),
        refund_amount NUMERIC(12,2) NOT NULL CONSTRAINT ck_refund_amount CHECK (refund_amount > 0),
        refunded_at TIMESTAMPTZ NOT NULL)""")
    op.execute("CREATE INDEX idx_orders_store_date ON business.orders (store_id, ordered_at)")
    op.execute("CREATE INDEX idx_items_order ON business.order_items (order_id)")
    op.execute("CREATE INDEX idx_items_product ON business.order_items (product_id)")
    op.execute("CREATE INDEX idx_refunds_order ON business.refunds (order_id)")
    op.execute("CREATE INDEX idx_refunds_date ON business.refunds (refunded_at)")
    op.execute("""CREATE TABLE identity.users (
        user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        email VARCHAR(254) NOT NULL UNIQUE, password_hash TEXT NOT NULL,
        is_active BOOLEAN NOT NULL DEFAULT TRUE)""")
    op.execute("""CREATE TABLE identity.roles (
        role_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, role_name VARCHAR(50) NOT NULL UNIQUE)""")
    op.execute("""CREATE TABLE identity.permissions (
        permission_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        permission_name VARCHAR(80) NOT NULL UNIQUE)""")
    op.execute("""CREATE TABLE identity.user_roles (
        user_id BIGINT REFERENCES identity.users(user_id), role_id BIGINT REFERENCES identity.roles(role_id),
        PRIMARY KEY (user_id, role_id))""")
    op.execute("""CREATE TABLE identity.role_permissions (
        role_id BIGINT REFERENCES identity.roles(role_id), permission_id BIGINT REFERENCES identity.permissions(permission_id),
        PRIMARY KEY (role_id, permission_id))""")
    op.execute("""CREATE TABLE identity.user_store_access (
        user_id BIGINT REFERENCES identity.users(user_id), store_id BIGINT REFERENCES business.stores(store_id),
        PRIMARY KEY (user_id, store_id))""")
    op.execute("GRANT USAGE ON SCHEMA identity TO bizops_identity")
    op.execute("GRANT SELECT ON ALL TABLES IN SCHEMA identity TO bizops_identity")
    op.execute("GRANT USAGE ON SCHEMA business TO bizops_reader")
    op.execute("GRANT SELECT ON ALL TABLES IN SCHEMA business TO bizops_reader")
    # Trusted fixed-query executor sets local scope. Missing or empty value denies all store rows.
    scope = "store_id = ANY (COALESCE(string_to_array(NULLIF(current_setting('bizops.store_ids', true), ''), ',')::bigint[], ARRAY[]::bigint[]))"
    for table in ("stores", "orders", "order_items", "refunds"):
        op.execute(f"ALTER TABLE business.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE business.{table} FORCE ROW LEVEL SECURITY")
        condition = scope if table in ("stores", "orders") else (
            f"EXISTS (SELECT 1 FROM business.orders o WHERE o.order_id = {table}.order_id)"
        )
        op.execute(f"CREATE POLICY scoped_read ON business.{table} FOR SELECT TO bizops_reader USING ({condition})")


def downgrade():
    # Destructive: local disposable environment only. No CASCADE on entire schemas.
    for table in ("identity.user_store_access", "identity.role_permissions", "identity.user_roles",
                  "identity.permissions", "identity.roles", "identity.users", "business.refunds",
                  "business.order_items", "business.orders", "business.products", "business.stores"):
        op.execute(f"DROP TABLE {table}")
    for schema in ("runtime", "knowledge", "identity", "business"):
        op.execute(f"DROP SCHEMA {schema}")
