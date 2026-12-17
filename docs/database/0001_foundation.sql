BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001_foundation

CREATE SCHEMA business;

REVOKE ALL ON SCHEMA business FROM PUBLIC;

CREATE SCHEMA identity;

REVOKE ALL ON SCHEMA identity FROM PUBLIC;

CREATE SCHEMA knowledge;

REVOKE ALL ON SCHEMA knowledge FROM PUBLIC;

CREATE SCHEMA runtime;

REVOKE ALL ON SCHEMA runtime FROM PUBLIC;

CREATE TABLE business.stores (
        store_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        store_name VARCHAR(100) NOT NULL, region VARCHAR(50) NOT NULL);

CREATE TABLE business.products (
        product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        product_name VARCHAR(200) NOT NULL, category VARCHAR(100) NOT NULL,
        current_price NUMERIC(12,2) NOT NULL CONSTRAINT ck_product_price CHECK (current_price >= 0));

CREATE TABLE business.orders (
        order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        store_id BIGINT NOT NULL REFERENCES business.stores(store_id),
        ordered_at TIMESTAMPTZ NOT NULL,
        status VARCHAR(20) NOT NULL CONSTRAINT ck_order_status CHECK (status IN ('pending','completed','cancelled')));

CREATE TABLE business.order_items (
        order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        order_id BIGINT NOT NULL REFERENCES business.orders(order_id),
        product_id BIGINT NOT NULL REFERENCES business.products(product_id),
        quantity INTEGER NOT NULL CONSTRAINT ck_item_quantity CHECK (quantity > 0),
        unit_price NUMERIC(12,2) NOT NULL CONSTRAINT ck_item_price CHECK (unit_price >= 0),
        discount_amount NUMERIC(12,2) NOT NULL DEFAULT 0,
        CONSTRAINT ck_item_discount CHECK (discount_amount >= 0 AND discount_amount <= quantity * unit_price));

CREATE TABLE business.refunds (
        refund_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        order_id BIGINT NOT NULL REFERENCES business.orders(order_id),
        refund_amount NUMERIC(12,2) NOT NULL CONSTRAINT ck_refund_amount CHECK (refund_amount > 0),
        refunded_at TIMESTAMPTZ NOT NULL);

CREATE INDEX idx_orders_store_date ON business.orders (store_id, ordered_at);

CREATE INDEX idx_items_order ON business.order_items (order_id);

CREATE INDEX idx_items_product ON business.order_items (product_id);

CREATE INDEX idx_refunds_order ON business.refunds (order_id);

CREATE INDEX idx_refunds_date ON business.refunds (refunded_at);

CREATE TABLE identity.users (
        user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        email VARCHAR(254) NOT NULL UNIQUE, password_hash TEXT NOT NULL,
        is_active BOOLEAN NOT NULL DEFAULT TRUE);

CREATE TABLE identity.roles (
        role_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, role_name VARCHAR(50) NOT NULL UNIQUE);

CREATE TABLE identity.permissions (
        permission_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        permission_name VARCHAR(80) NOT NULL UNIQUE);

CREATE TABLE identity.user_roles (
        user_id BIGINT REFERENCES identity.users(user_id), role_id BIGINT REFERENCES identity.roles(role_id),
        PRIMARY KEY (user_id, role_id));

CREATE TABLE identity.role_permissions (
        role_id BIGINT REFERENCES identity.roles(role_id), permission_id BIGINT REFERENCES identity.permissions(permission_id),
        PRIMARY KEY (role_id, permission_id));

CREATE TABLE identity.user_store_access (
        user_id BIGINT REFERENCES identity.users(user_id), store_id BIGINT REFERENCES business.stores(store_id),
        PRIMARY KEY (user_id, store_id));

GRANT USAGE ON SCHEMA identity TO bizops_identity;

GRANT SELECT ON ALL TABLES IN SCHEMA identity TO bizops_identity;

GRANT USAGE ON SCHEMA business TO bizops_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA business TO bizops_reader;

ALTER TABLE business.stores ENABLE ROW LEVEL SECURITY;

ALTER TABLE business.stores FORCE ROW LEVEL SECURITY;

CREATE POLICY scoped_read ON business.stores FOR SELECT TO bizops_reader USING (store_id = ANY (COALESCE(string_to_array(NULLIF(current_setting('bizops.store_ids', true), ''), ',')::bigint[], ARRAY[]::bigint[])));

ALTER TABLE business.orders ENABLE ROW LEVEL SECURITY;

ALTER TABLE business.orders FORCE ROW LEVEL SECURITY;

CREATE POLICY scoped_read ON business.orders FOR SELECT TO bizops_reader USING (store_id = ANY (COALESCE(string_to_array(NULLIF(current_setting('bizops.store_ids', true), ''), ',')::bigint[], ARRAY[]::bigint[])));

ALTER TABLE business.order_items ENABLE ROW LEVEL SECURITY;

ALTER TABLE business.order_items FORCE ROW LEVEL SECURITY;

CREATE POLICY scoped_read ON business.order_items FOR SELECT TO bizops_reader USING (EXISTS (SELECT 1 FROM business.orders o WHERE o.order_id = order_items.order_id));

ALTER TABLE business.refunds ENABLE ROW LEVEL SECURITY;

ALTER TABLE business.refunds FORCE ROW LEVEL SECURITY;

CREATE POLICY scoped_read ON business.refunds FOR SELECT TO bizops_reader USING (EXISTS (SELECT 1 FROM business.orders o WHERE o.order_id = refunds.order_id));

INSERT INTO alembic_version (version_num) VALUES ('0001_foundation') RETURNING alembic_version.version_num;

COMMIT;

