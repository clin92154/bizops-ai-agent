"""Controlled administrative job for fresh AND existing v0.2 databases.

Never rotates an existing password. Verify the dedicated login is not privileged.
"""

import os

import psycopg
from psycopg import sql


def main():
    ingest = os.environ["INGEST_DB_PASSWORD"]
    if len(ingest) < 24:
        raise SystemExit("Ingestion password too short")
    password = os.environ["RUNTIME_DB_PASSWORD"]
    if len(password) < 24:
        raise SystemExit("Runtime password must have at least 24 characters")
    with psycopg.connect(
        host=os.environ.get("DB_HOST", "db"),
        port=int(os.environ.get("DB_PORT", "5432")),
        dbname=os.environ["DB_NAME"],
        user="bizops_migrator",
        password=os.environ["MIGRATION_DB_PASSWORD"],
        connect_timeout=5,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_xact_lock(230031)")
            cur.execute("""SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolinherit, rolbypassrls,
                           EXISTS(SELECT 1 FROM pg_auth_members WHERE member = r.oid)
                           FROM pg_roles r WHERE rolname = 'bizops_runtime'""")
            role = cur.fetchone()
            if role is None:
                cur.execute(
                    sql.SQL(
                        "CREATE ROLE bizops_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                        "NOINHERIT NOBYPASSRLS PASSWORD {}"
                    ).format(sql.Literal(password))
                )
            elif role != (True, False, False, False, False, False, False):
                raise SystemExit("Existing runtime role is not least privilege; inspect manually")
            cur.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO bizops_runtime").format(sql.Identifier(os.environ["DB_NAME"]))
            )
            cur.execute("""SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole, rolinherit, rolbypassrls,
                           EXISTS(SELECT 1 FROM pg_auth_members WHERE member = r.oid)
                           FROM pg_roles r WHERE rolname = 'bizops_ingest'""")
            role = cur.fetchone()
            if role is None:
                cur.execute(
                    sql.SQL(
                        "CREATE ROLE bizops_ingest LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                        "NOINHERIT NOBYPASSRLS PASSWORD {}"
                    ).format(sql.Literal(ingest))
                )
            elif role != (True, False, False, False, False, False, False):
                raise SystemExit("Existing runtime role is not least privilege; inspect manually")
            cur.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO bizops_ingest").format(sql.Identifier(os.environ["DB_NAME"]))
            )
    print("Runtime role provisioned; existing password not changed.")


if __name__ == "__main__":
    main()
