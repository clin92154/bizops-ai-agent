"""PostgreSQL queue, lease/fencing, operation ledger, checkpoints and owner-scoped reads.

All SQL is fixed, parameters bound. Worker role is trusted service role, not end-user RLS.
"""
import hashlib
import json
from uuid import uuid4

from sqlalchemy import text

from app.core.errors import DomainError


class LostClaim(Exception):
    """Lease expired or another worker has claimed/finished the run."""


def dump(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def lookup(row):
    return dict(row) if row is not None else None


class RuntimeRepository:
    def __init__(self, engine, settings):
        self.engine = engine
        self.settings = settings

    def create_conversation(self, owner):
        with self.engine.begin() as conn:
            return dict(conn.execute(text("""
                INSERT INTO runtime.conversations(conversation_id, owner_id)
                VALUES (:id, :owner) RETURNING conversation_id, created_at
            """), {"id": uuid4(), "owner": owner}).mappings().one())

    def create_run(self, owner, request, key):
        payload = dump(request.model_dump(mode="json"))
        digest = hashlib.sha256(payload.encode()).hexdigest()
        with self.engine.begin() as conn:
            # Serialize per owner: idempotency and queue quota cannot race.
            conn.execute(text("SELECT pg_advisory_xact_lock(hashtextextended('agent-owner:' || CAST(:owner AS text), 0))"),
                         {"owner": owner})
            exists = conn.scalar(text("""
                SELECT 1 FROM runtime.conversations WHERE conversation_id=:conversation AND owner_id=:owner
            """), {"conversation": request.conversation_id, "owner": owner})
            if not exists:
                raise DomainError("NOT_FOUND", "Resource not found", 404)
            previous = conn.execute(text("""
                SELECT * FROM runtime.runs WHERE owner_id=:owner AND idempotency_key=:key
            """), {"owner": owner, "key": key}).mappings().one_or_none()
            if previous:
                if previous["payload_hash"] != digest:
                    raise DomainError("IDEMPOTENCY_CONFLICT", "Idempotency key already used", 409)
                return dict(previous)
            count = conn.scalar(text("""
                SELECT count(*) FROM runtime.runs WHERE owner_id=:owner
                    AND status IN ('pending','running') AND deadline_at > clock_timestamp()
            """), {"owner": owner})
            if count >= self.settings.agent_queue_limit:
                raise DomainError("QUEUE_FULL", "Too many outstanding runs", 429)
            return dict(conn.execute(text("""
                INSERT INTO runtime.runs(run_id, conversation_id, owner_id, idempotency_key,
                    payload_hash, request, store_id, deadline_at)
                VALUES (:id,:conversation,:owner,:key,:digest,CAST(:payload AS jsonb),:store,
                        clock_timestamp()+make_interval(secs=>:deadline)) RETURNING *
            """), {"id": uuid4(), "conversation": request.conversation_id, "owner": owner, "key": key,
                   "digest": digest, "payload": payload, "store": request.store_id,
                   "deadline": self.settings.agent_deadline_seconds}).mappings().one())

    def get_run(self, owner, run_id):
        with self.engine.connect() as conn:
            return lookup(conn.execute(text("SELECT * FROM runtime.runs WHERE run_id=:id AND owner_id=:owner"),
                                       {"id": run_id, "owner": owner}).mappings().one_or_none())

    def preference(self, owner):
        with self.engine.connect() as conn:
            return conn.scalar(text("SELECT report_format FROM runtime.preferences WHERE owner_id=:owner"),
                               {"owner": owner}) or "summary"

    def set_preference(self, owner, value):
        with self.engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO runtime.preferences(owner_id, report_format) VALUES (:owner,:value)
                ON CONFLICT(owner_id) DO UPDATE SET report_format=excluded.report_format,
                    updated_at=clock_timestamp()
            """), {"owner": owner, "value": value})

    def delete_preference(self, owner):
        with self.engine.begin() as conn:
            conn.execute(text("DELETE FROM runtime.preferences WHERE owner_id=:owner"), {"owner": owner})

    def expire(self):
        """Sweep bounded batch; skip locked rows. Return terminal records for metrics."""
        with self.engine.begin() as conn:
            return [dict(r) for r in conn.execute(text("""
                WITH expired AS (
                    SELECT run_id FROM runtime.runs WHERE status IN ('pending','running')
                    AND (deadline_at <= clock_timestamp() OR
                         (status='running' AND lease_until <= clock_timestamp() AND attempt >= :attempts))
                    ORDER BY created_at LIMIT 100 FOR UPDATE SKIP LOCKED
                )
                UPDATE runtime.runs r SET status='timed_out', error_code='RUN_EXPIRED',
                  finished_at=clock_timestamp(), claim_token=NULL, lease_until=NULL
                FROM expired WHERE r.run_id=expired.run_id RETURNING r.*
            """), {"attempts": self.settings.agent_max_attempts}).mappings()]

    def claim(self):
        with self.engine.begin() as conn:
            return lookup(conn.execute(text("""
                WITH candidate AS (
                    SELECT run_id FROM runtime.runs
                    WHERE (status='pending' OR (status='running' AND lease_until <= clock_timestamp()))
                      AND deadline_at > clock_timestamp() AND attempt < :attempts
                    ORDER BY created_at, run_id LIMIT 1 FOR UPDATE SKIP LOCKED
                )
                UPDATE runtime.runs r SET status='running', attempt=r.attempt+1, claim_token=:token,
                  lease_until=LEAST(deadline_at, clock_timestamp()+make_interval(secs=>:lease))
                FROM candidate WHERE r.run_id=candidate.run_id RETURNING r.*
            """), {"attempts": self.settings.agent_max_attempts, "lease": self.settings.agent_lease_seconds,
                   "token": uuid4()}).mappings().one_or_none())

    def _lock(self, conn, run):
        row = conn.execute(text("""
            SELECT * FROM runtime.runs WHERE run_id=:id AND claim_token=:token AND status='running'
              AND lease_until > clock_timestamp() AND deadline_at > clock_timestamp() FOR UPDATE
        """), {"id": run["run_id"], "token": run["claim_token"]}).mappings().one_or_none()
        if row is None:
            raise LostClaim()
        return row

    def touch(self, run):
        """Fenced heartbeat before a bounded operation."""
        with self.engine.begin() as conn:
            self._lock(conn, run)
            conn.execute(text("""
                UPDATE runtime.runs SET lease_until=LEAST(deadline_at,
                  clock_timestamp()+make_interval(secs=>:lease)) WHERE run_id=:id
            """), {"lease": self.settings.agent_lease_seconds, "id": run["run_id"]})

    def checkpoint(self, run):
        with self.engine.begin() as conn:
            self._lock(conn, run)
            return lookup(conn.execute(text("SELECT stage,state,version FROM runtime.checkpoints WHERE run_id=:id"),
                                       {"id": run["run_id"]}).mappings().one_or_none())

    def save_checkpoint(self, run, stage, state):
        with self.engine.begin() as conn:
            self._lock(conn, run)
            conn.execute(text("""
                INSERT INTO runtime.checkpoints(run_id,stage,state) VALUES (:id,:stage,CAST(:state AS jsonb))
                ON CONFLICT(run_id) DO UPDATE SET stage=excluded.stage,state=excluded.state,
                   version=runtime.checkpoints.version+1,updated_at=clock_timestamp()
            """), {"id": run["run_id"], "stage": stage, "state": dump(state)})

    def reserve_model(self, run, estimated_tokens):
        with self.engine.begin() as conn:
            row = self._lock(conn, run)
            # Count attempts before network I/O (crash-safe). Estimate includes output reserve.
            if (row["model_calls"] >= self.settings.agent_model_calls or
                    max(row["input_tokens"] + row["output_tokens"] + estimated_tokens,
                        (row["model_calls"]+1)*estimated_tokens) > self.settings.agent_max_total_tokens):
                raise DomainError("MODEL_BUDGET", "Model budget exhausted", 422)
            conn.execute(text("UPDATE runtime.runs SET model_calls=model_calls+1 WHERE run_id=:id"),
                         {"id": run["run_id"]})

    def add_usage(self, run, input_tokens, output_tokens):
        if type(input_tokens) is not int or type(output_tokens) is not int or min(input_tokens, output_tokens) < 0:
            raise ValueError("Invalid usage")
        with self.engine.begin() as conn:
            row = self._lock(conn, run)
            total = row["input_tokens"] + row["output_tokens"] + input_tokens + output_tokens
            conn.execute(text("""
                UPDATE runtime.runs SET input_tokens=input_tokens+:i, output_tokens=output_tokens+:o
                WHERE run_id=:id
            """), {"i": input_tokens, "o": output_tokens, "id": run["run_id"]})
        # Persist actual usage even if over budget.
        if total > self.settings.agent_max_total_tokens:
            raise DomainError("MODEL_BUDGET", "Model budget exhausted", 422)

    def get_evidence(self, run, period):
        with self.engine.begin() as conn:
            self._lock(conn, run)
            return conn.scalar(text("SELECT payload FROM runtime.evidence WHERE run_id=:id AND period=:period"),
                               {"id": run["run_id"], "period": period})

    def save_evidence(self, run, evidence):
        # For read-only tools, crash before this transaction may repeat a query. No writes to business.
        # Ledger and evidence are atomic and immutable for a logical period.
        with self.engine.begin() as conn:
            self._lock(conn, run)
            conn.execute(text("""
                INSERT INTO runtime.tool_operations(run_id,operation_key,status) VALUES (:id,:period,'completed')
                ON CONFLICT(run_id,operation_key) DO NOTHING
            """), {"id": run["run_id"], "period": evidence.period})
            conn.execute(text("""
                INSERT INTO runtime.evidence(evidence_id,run_id,period,payload)
                VALUES (:eid,:id,:period,CAST(:payload AS jsonb))
                ON CONFLICT(run_id,period) DO NOTHING
            """), {"id": run["run_id"], "eid": evidence.evidence_id, "period": evidence.period,
                   "payload": dump(evidence.model_dump(mode="json"))})

    def finish(self, run, status, result=None, error=None):
        with self.engine.begin() as conn:
            self._lock(conn, run)
            if status == "forbidden":
                conn.execute(text("""
                    INSERT INTO runtime.tool_operations(run_id,operation_key,status)
                    VALUES (:id,'authorization','denied') ON CONFLICT DO NOTHING
                """), {"id": run["run_id"]})
            return dict(conn.execute(text("""
                UPDATE runtime.runs SET status=:status,result=CAST(:result AS jsonb),error_code=:error,
                  finished_at=clock_timestamp(),claim_token=NULL,lease_until=NULL WHERE run_id=:id RETURNING *
            """), {"status": status, "result": dump(result) if result is not None else None,
                   "error": error, "id": run["run_id"]}).mappings().one())
