"""Offline reference encoder + exact cosine and PostgreSQL FTS with reciprocal rank fusion."""

import hashlib
import re
from typing import Protocol

from prometheus_client import Histogram
from pydantic import BaseModel, Field
from sqlalchemy import text

from app.modules.analytics.service import require_permission, require_store

SEARCH = Histogram("bizops_retrieval_seconds", "Hybrid query time")


def tokens(value):
    words = re.findall(r"[\u3400-\u9fff]+|[a-z0-9]+", value.lower())
    return [
        token
        for w in words
        for token in ([w[i : i + 2] for i in range(len(w) - 1)] if not w.isascii() and len(w) > 1 else [w])
    ]


class Encoder(Protocol):
    def embed(self, value: str) -> list[float]: ...


class FakeEncoder:
    """Stable feature hashing. No claim of semantic equivalence to a trained encoder."""

    def embed(self, value):
        vector = [0.0] * 128
        for word in tokens(value):
            vector[hashlib.sha256(word.encode()).digest()[0] % 128] += 1
        if not any(vector):
            raise ValueError("Empty embedding")
        return vector


class Passage(BaseModel):
    store_id: int
    doc: int
    source: str
    rev: int
    seq: int
    passage: str = Field(max_length=480)
    score: float


QUERY = text("""
WITH allowed AS MATERIALIZED (
 SELECT d.store_id,d.source,c.*,ts_rank_cd(terms,q) AS lexical,
        embedding <=> CAST(:vec AS vector) AS distance
 FROM knowledge.chunks c JOIN knowledge.documents d ON d.id=c.doc AND d.active=c.rev
 CROSS JOIN to_tsquery('simple',:terms) q
 WHERE d.store_id=:store AND d.enabled
), ranks AS (
 SELECT *,row_number() OVER(ORDER BY distance,doc,seq) dr,
          row_number() OVER(ORDER BY lexical DESC,doc,seq) sr FROM allowed
)
SELECT store_id,doc,source,rev,seq,passage,
 (CASE WHEN dr<=30 THEN 1.0/(60+dr) ELSE 0 END +
  CASE WHEN sr<=30 THEN 1.0/(60+sr) ELSE 0 END) score
 FROM ranks WHERE lexical>0 AND (dr<=30 OR sr<=30)
 ORDER BY score DESC,doc,seq LIMIT :k
""")


@SEARCH.time()
def search(engine, user, store, query, k=5, encoder: Encoder = FakeEncoder()):
    require_permission(user, "sales:read")
    require_store(user, store)
    words = tokens(query)
    if not words:
        return []
    params = dict(
        store=store, terms=" | ".join(dict.fromkeys(words)), vec=str(encoder.embed(query)), k=min(max(k, 1), 10)
    )
    with engine.begin() as db:
        db.execute(text("SELECT set_config('bizops.sop_store',:s,true)"), dict(s=str(store)))
        return [Passage(**row) for row in db.execute(QUERY, params).mappings()]
