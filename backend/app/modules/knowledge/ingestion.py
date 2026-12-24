"""Trusted operator CLI and single-job worker. Local CPU encoder only inside transaction."""

import argparse
import hashlib
import logging
import os
import random
import time
from pathlib import Path

from prometheus_client import Counter, Histogram, start_http_server
from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from .retrieval import FakeEncoder, tokens

JOBS = Counter("bizops_ingestion_jobs_total", "Finished attempts", ["status"])
LAG = Histogram("bizops_publish_seconds", "Submit to publish", buckets=(1, 5, 30, 60, 300, 600, 900))


def writer():
    return create_engine(
        URL.create(
            "postgresql+psycopg",
            username="bizops_ingest",
            password=os.environ["INGEST_DB_PASSWORD"],
            host=os.getenv("DB_HOST", "db"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=os.environ["DB_NAME"],
        ),
        pool_size=1,
        max_overflow=0,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"connect_timeout": 3, "options": "-c statement_timeout=5000 -c lock_timeout=2000"},
    )


def chunks(body):
    for paragraph in body.replace("\r\n", "\n").split("\n\n"):
        for i in range(0, len(paragraph), 420):
            section = paragraph[i : i + 480].strip()
            if tokens(section):
                yield section
            if i + 480 >= len(paragraph):
                break


def submit(engine, store, source, body):
    if not body.strip() or len(body) > 100000 or not source.strip() or "\x00" in body:
        raise ValueError("Expected 1–100000 characters")
    digest = hashlib.sha256(body.encode()).hexdigest()
    with engine.begin() as db:
        params = dict(s=store, n=source)
        db.execute(
            text("""INSERT INTO knowledge.documents(store_id,source)
             VALUES(:s,:n) ON CONFLICT DO NOTHING"""),
            params,
        )
        doc, rev, enabled = db.execute(
            text("""SELECT id,latest,enabled FROM knowledge.documents
             WHERE store_id=:s AND source=:n FOR UPDATE"""),
            params,
        ).one()
        if not enabled:
            raise ValueError("Revoked source")
        p = dict(d=doc, r=rev)
        if db.scalar(text("SELECT digest FROM knowledge.versions WHERE doc=:d AND rev=:r"), p) == digest:
            return doc, rev
        p.update(r=rev + 1, h=digest, b=body)
        db.execute(text("INSERT INTO knowledge.versions(doc,rev,digest,body) VALUES(:d,:r,:h,:b)"), p)
        db.execute(text("UPDATE knowledge.documents SET latest=:r WHERE id=:d"), p)
        db.execute(text("INSERT INTO knowledge.ingestion_jobs(doc,rev) VALUES(:d,:r)"), p)
        return doc, rev + 1


def control(engine, doc, action):
    with engine.begin() as db:
        statement = {
            "revoke": "UPDATE knowledge.documents SET enabled=false WHERE id=:d AND enabled",
            "retry": """UPDATE knowledge.ingestion_jobs j SET attempts=0,due=now(),status='queued',error=NULL
            FROM knowledge.documents d WHERE d.id=j.doc AND d.latest=j.rev AND d.enabled
            AND j.doc=:d AND j.status='dead'""",
        }[action]
        if not db.execute(text(statement), dict(d=doc)).rowcount:
            raise ValueError("No matching document or dead job")


def process(engine, encoder=FakeEncoder()):
    with engine.begin() as db:
        job = db.execute(
            text("""SELECT j.doc,j.rev,j.attempts,v.body,d.enabled,d.latest
            FROM knowledge.ingestion_jobs j JOIN knowledge.versions v USING(doc,rev)
            JOIN knowledge.documents d ON d.id=j.doc
            WHERE j.status='queued' AND j.due<=now() ORDER BY due
            LIMIT 1 FOR UPDATE OF j,d SKIP LOCKED""")
        ).first()
        if not job:
            return None
        p = dict(d=job.doc, r=job.rev, err=None, delay=0)
        status = "obsolete"
        if job.enabled and job.latest == job.rev:
            try:
                with db.begin_nested():
                    parts = list(chunks(job.body))
                    if not parts or len(parts) > 512:
                        raise ValueError("Invalid chunk count")
                    rows = [
                        dict(d=job.doc, r=job.rev, i=i, t=t, words=" ".join(tokens(t)), vec=str(encoder.embed(t)))
                        for i, t in enumerate(parts)
                    ]
                    db.execute(
                        text("""INSERT INTO knowledge.chunks VALUES
                       (:d,:r,:i,:t,to_tsvector('simple',:words),CAST(:vec AS vector))"""),
                        rows,
                    )
                    db.execute(text("UPDATE knowledge.documents SET active=:r WHERE id=:d"), p)
                    lag = db.scalar(
                        text("""UPDATE knowledge.versions SET published=clock_timestamp()
                       WHERE doc=:d AND rev=:r RETURNING extract(epoch FROM published-created)"""),
                        p,
                    )
                status = "done"
            except Exception as exc:
                status = "dead" if job.attempts >= 2 else "queued"
                p.update(err=type(exc).__name__, delay=2**job.attempts + random.random())
        db.execute(
            text("""UPDATE knowledge.ingestion_jobs SET status=:status,attempts=attempts+1,
            error=:err,due=clock_timestamp()+make_interval(secs=>:delay) WHERE doc=:d AND rev=:r"""),
            dict(p, status=status),
        )
    JOBS.labels(status).inc()
    if status == "done":
        LAG.observe(float(lag))
    return status


def main():
    parser = argparse.ArgumentParser()
    cmds = parser.add_subparsers(required=True, dest="action")
    put = cmds.add_parser("submit")
    put.add_argument("store", type=int)
    put.add_argument("source")
    put.add_argument("path", type=Path)
    for name in ("revoke", "retry"):
        cmds.add_parser(name).add_argument("doc", type=int)
    cmds.add_parser("worker")
    args = parser.parse_args()
    engine = writer()
    if args.action == "submit":
        print(submit(engine, args.store, args.source, args.path.read_text(encoding="utf-8-sig")))
    elif args.action == "worker":
        start_http_server(9101)
        while True:
            try:
                if not process(engine):
                    time.sleep(0.5)
            except SQLAlchemyError:
                logging.error("ingestion_database_unavailable")
                time.sleep(3)
    else:
        control(engine, args.doc, args.action)


if __name__ == "__main__":
    main()
