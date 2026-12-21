"""Durable Agent runtime. Requires provisioned bizops_runtime login role.

Additive on v0.2.0: no change to business/identity tables or reader policies.
"""
from alembic import op

revision = "0002_agent_runtime"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""CREATE TABLE runtime.conversations (
        conversation_id UUID PRIMARY KEY,
        owner_id BIGINT NOT NULL REFERENCES identity.users(user_id),
        created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
        UNIQUE(conversation_id, owner_id))""")
    op.execute("""CREATE TABLE runtime.runs (
        run_id UUID PRIMARY KEY,
        conversation_id UUID NOT NULL,
        owner_id BIGINT NOT NULL,
        idempotency_key VARCHAR(128) NOT NULL,
        payload_hash CHAR(64) NOT NULL,
        request JSONB NOT NULL,
        store_id BIGINT NOT NULL,
        status VARCHAR(24) NOT NULL DEFAULT 'pending'
          CHECK (status IN ('pending','running','completed','insufficient_data','forbidden','failed','timed_out')),
        created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
        deadline_at TIMESTAMPTZ NOT NULL,
        finished_at TIMESTAMPTZ,
        lease_until TIMESTAMPTZ,
        claim_token UUID,
        attempt INT NOT NULL DEFAULT 0 CHECK(attempt >= 0),
        model_calls INT NOT NULL DEFAULT 0 CHECK(model_calls >= 0),
        input_tokens INT NOT NULL DEFAULT 0 CHECK(input_tokens >= 0),
        output_tokens INT NOT NULL DEFAULT 0 CHECK(output_tokens >= 0),
        error_code VARCHAR(64),
        result JSONB,
        FOREIGN KEY(conversation_id, owner_id)
            REFERENCES runtime.conversations(conversation_id, owner_id),
        UNIQUE(owner_id, idempotency_key))""")
    op.execute("CREATE INDEX idx_run_queue ON runtime.runs(status, created_at)")
    op.execute("CREATE INDEX idx_run_owner_status ON runtime.runs(owner_id, status)")
    op.execute("""CREATE TABLE runtime.checkpoints (
        run_id UUID PRIMARY KEY REFERENCES runtime.runs(run_id),
        stage VARCHAR(24) NOT NULL CHECK(stage IN ('planned','queried')),
        state JSONB NOT NULL, version INTEGER NOT NULL DEFAULT 1,
        updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp())""")
    op.execute("""CREATE TABLE runtime.tool_operations (
        run_id UUID NOT NULL REFERENCES runtime.runs(run_id),
        operation_key VARCHAR(32) NOT NULL,
        status VARCHAR(16) NOT NULL CHECK(status IN ('completed','denied')),
        created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(run_id, operation_key))""")
    op.execute("""CREATE TABLE runtime.evidence (
        evidence_id UUID PRIMARY KEY,
        run_id UUID NOT NULL REFERENCES runtime.runs(run_id),
        period VARCHAR(16) NOT NULL CHECK(period IN ('current','previous')),
        payload JSONB NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
        UNIQUE(run_id, period))""")
    op.execute("""CREATE TABLE runtime.preferences (
        owner_id BIGINT PRIMARY KEY REFERENCES identity.users(user_id),
        report_format VARCHAR(16) NOT NULL CHECK(report_format IN ('summary','table')),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp())""")
    op.execute("GRANT USAGE ON SCHEMA runtime TO bizops_runtime")
    op.execute("GRANT SELECT, INSERT ON runtime.conversations TO bizops_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE ON runtime.runs, runtime.checkpoints TO bizops_runtime")
    op.execute("GRANT SELECT, INSERT ON runtime.evidence, runtime.tool_operations TO bizops_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON runtime.preferences TO bizops_runtime")
    # Application-only shared runtime role, no arbitrary SQL interface.
    # Owner filtering on all public reads; worker accesses queue across owners.


def downgrade():
    for name in ("preferences", "evidence", "tool_operations", "checkpoints", "runs", "conversations"):
        op.execute(f"DROP TABLE runtime.{name}")
    op.execute("REVOKE USAGE ON SCHEMA runtime FROM bizops_runtime")
