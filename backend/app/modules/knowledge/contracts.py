from datetime import date, datetime, timezone
import os
from typing import Literal

import jwt
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.modules.analytics.schemas import SalesRead
from .retrieval import Passage


class Consult(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    store_id: int = Field(gt=0, le=2**63 - 1)
    mode: Literal["sales", "sop", "both"]
    query: str | None = Field(None, min_length=1, max_length=200)
    start: date | None = None
    end: date | None = None

    @model_validator(mode="after")
    def valid(self):
        if self.mode != "sales" and not self.query:
            raise ValueError("Missing SOP query")
        if self.mode != "sop" and (not self.start or not self.end or not 1 <= (self.end - self.start).days <= 366):
            raise ValueError("Invalid sales period")
        return self


class Result(BaseModel):
    status: Literal["ok", "no_data", "forbidden", "unavailable", "timeout"]
    as_of: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    sales: SalesRead | None = None
    passages: list[Passage] = Field(default_factory=list, max_length=5)


class Answer(BaseModel):
    status: Literal["completed", "partial", "insufficient_data", "unavailable"]
    answer: str
    evidence: dict[str, Result]


def secret():
    key = os.environ["MCP_SECRET"]
    if len(key) < 32:
        raise ValueError("MCP secret too short")
    return key


def delegate(uid, store, mode):
    now = int(datetime.now(timezone.utc).timestamp())
    return jwt.encode(
        dict(iss="bizops-agent", aud="bizops-mcp", sub=str(uid), store=store, mode=mode, iat=now, exp=now + 30),
        secret(),
        algorithm="HS256",
    )


def verify(token):
    return jwt.decode(
        token,
        secret(),
        algorithms=["HS256"],
        issuer="bizops-agent",
        audience="bizops-mcp",
        options={"require": ["sub", "iat", "exp", "store", "mode"]},
    )
