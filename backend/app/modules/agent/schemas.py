"""Public contracts and model output. All scope is selected explicitly by the client."""
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Status = Literal["pending", "running", "completed", "insufficient_data", "forbidden", "failed", "timed_out"]
ReportFormat = Literal["summary", "table"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConversationRead(StrictModel):
    conversation_id: UUID
    created_at: datetime


class RunCreate(StrictModel):
    conversation_id: UUID
    question: str = Field(min_length=1, max_length=1000)
    store_id: int = Field(gt=0, le=9223372036854775807, strict=True)
    start: date
    end: date
    compare_start: date | None = None
    compare_end: date | None = None

    @model_validator(mode="after")
    def valid_periods(self):
        days = (self.end - self.start).days
        if not 1 <= days <= 366:
            raise ValueError("Require 1-366 days, exclusive end")
        if (self.compare_start is None) != (self.compare_end is None):
            raise ValueError("Both comparison dates are required")
        if self.compare_start is not None:
            if (self.compare_end - self.compare_start).days != days or self.compare_end > self.start:
                raise ValueError("Comparison must be earlier, non-overlapping, equal-length")
        if not self.question.strip():
            raise ValueError("Question required")
        return self


class Plan(StrictModel):
    intent: Literal["revenue", "comparison", "unknown"]
    tool: Literal["get_sales", "none"]

    @model_validator(mode="after")
    def valid_pair(self):
        if (self.intent == "unknown") != (self.tool == "none"):
            raise ValueError("Invalid tool for intent")
        return self


class Evidence(StrictModel):
    evidence_id: UUID
    period: Literal["current", "previous"]
    store_id: int
    start: date
    end: date
    timezone: Literal["Asia/Taipei"] = "Asia/Taipei"
    currency: Literal["TWD"] = "TWD"
    gross_sales: str
    discount: str
    refunds: str
    net_sales: str
    order_count: int
    average_order_value: str | None
    source: Literal["business.orders/order_items/refunds"] = "business.orders/order_items/refunds"
    as_of: datetime


class Result(StrictModel):
    intent: Literal["revenue", "comparison", "unknown"]
    report_format: ReportFormat = "summary"
    answer: str
    evidence: list[Evidence] = Field(default_factory=list)
    growth_percent: str | None = None


class RunRead(StrictModel):
    run_id: UUID
    conversation_id: UUID
    status: Status
    store_id: int
    created_at: datetime
    finished_at: datetime | None
    attempt: int
    model_calls: int
    input_tokens: int
    output_tokens: int
    error_code: str | None
    result: Result | None


class Preference(StrictModel):
    report_format: ReportFormat = "summary"
