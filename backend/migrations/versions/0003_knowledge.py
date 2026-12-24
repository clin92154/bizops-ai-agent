"""Private version history, transaction-local reader ACL, dedicated writer."""

from alembic import op

revision = "0003_knowledge"
down_revision = "0002_agent_runtime"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("""CREATE TABLE knowledge.documents(
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        store_id bigint NOT NULL REFERENCES business.stores,
        source text NOT NULL CHECK(length(source) BETWEEN 1 AND 160),
        enabled boolean NOT NULL DEFAULT true,
        latest int NOT NULL DEFAULT 0, active int, UNIQUE(store_id,source))""")
    op.execute("""CREATE TABLE knowledge.versions(
        doc bigint REFERENCES knowledge.documents, rev int CHECK(rev>0),
        digest text NOT NULL, body text NOT NULL, created timestamptz DEFAULT now() NOT NULL,
        published timestamptz, PRIMARY KEY(doc,rev))""")
    op.execute("""ALTER TABLE knowledge.documents ADD FOREIGN KEY(id,active)
                  REFERENCES knowledge.versions(doc,rev)""")
    op.execute("""CREATE TABLE knowledge.ingestion_jobs(
        doc bigint, rev int, attempts int NOT NULL DEFAULT 0,
        due timestamptz NOT NULL DEFAULT now(), error text,
        status text NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','done','dead','obsolete')),
        PRIMARY KEY(doc,rev), FOREIGN KEY(doc,rev) REFERENCES knowledge.versions)""")
    op.execute("CREATE INDEX due_jobs ON knowledge.ingestion_jobs(due) WHERE status='queued'")
    op.execute("""CREATE TABLE knowledge.chunks(
        doc bigint, rev int, seq int, passage text NOT NULL, terms tsvector NOT NULL,
        embedding vector(128) NOT NULL, PRIMARY KEY(doc,rev,seq),
        FOREIGN KEY(doc,rev) REFERENCES knowledge.versions)""")
    op.execute("CREATE INDEX chunk_terms ON knowledge.chunks USING gin(terms)")
    op.execute("CREATE INDEX chunk_vectors ON knowledge.chunks USING hnsw(embedding vector_cosine_ops)")
    op.execute("GRANT USAGE ON SCHEMA knowledge TO bizops_reader,bizops_ingest")
    scope = "store_id = NULLIF(current_setting('bizops.sop_store',true),'')::bigint"
    for table in ("documents", "versions", "ingestion_jobs", "chunks"):
        op.execute(f"ALTER TABLE knowledge.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE knowledge.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"GRANT SELECT,INSERT,UPDATE ON knowledge.{table} TO bizops_ingest")
        op.execute(f"CREATE POLICY writer ON knowledge.{table} TO bizops_ingest USING(true) WITH CHECK(true)")
        if table in ("documents", "chunks"):
            op.execute(f"GRANT SELECT ON knowledge.{table} TO bizops_reader")
            cond = (
                f"enabled AND {scope}"
                if table == "documents"
                else ("EXISTS(SELECT 1 FROM knowledge.documents d WHERE d.id=chunks.doc AND d.active=chunks.rev)")
            )
            op.execute(f"CREATE POLICY scoped ON knowledge.{table} FOR SELECT TO bizops_reader USING({cond})")


def downgrade():
    op.execute("DROP TABLE knowledge.chunks,knowledge.ingestion_jobs,knowledge.versions,knowledge.documents")
