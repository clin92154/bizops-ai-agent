"""Bounded LangGraph workflow, with explicit PostgreSQL checkpoints and replay.

Graph resumes from the latest committed stage; no framework in-memory checkpointer.
"""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import random
import time
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from app.core.errors import DomainError
from .providers import ProviderError, INSTRUCTIONS
from .schemas import Evidence, Plan, Result, RunCreate
from .telemetry import MODEL_CALLS, TOKENS, TOOLS, TOOL_SECONDS, span


class State(TypedDict, total=False):
    stage: str
    plan: dict
    result: dict
    status: str


def remaining(run):
    return (run["deadline_at"] - datetime.now(timezone.utc)).total_seconds()


def check_deadline(run):
    if remaining(run) <= 0:
        raise DomainError("RUN_EXPIRED", "Run deadline exceeded", 504)


def has_observations(evidence):
    return evidence.order_count > 0 or Decimal(evidence.refunds) != 0


def render(plan, evidence, report_format):
    """Deterministic result: no LLM can invent money, period, evidence IDs or percentages."""
    current = evidence[0] if evidence else None
    previous = evidence[1] if len(evidence) == 2 else None
    result = Result(intent=plan.intent, answer="", report_format=report_format, evidence=evidence)
    if plan.intent == "unknown":
        result.answer = "目前僅支援指定門市營收與期間比較。請提供明確需求。"
        return "insufficient_data", result
    if current is None or not has_observations(current):
        result.answer = "指定期間沒有足夠的交易或退款證據，不將缺少資料解讀為零營收。"
        return "insufficient_data", result
    prefix = f"門市 {current.store_id}｜{current.start} 至 {current.end}（不含結束日）"
    if report_format == "table":
        result.answer = (prefix + f"\n| 指標 | 金額 TWD |\n|---|---:|\n| 毛營收 | {current.gross_sales} |"
                         f"\n| 折扣 | {current.discount} |\n| 退款 | {current.refunds} |\n| 淨營收 | {current.net_sales} |")
    else:
        result.answer = prefix + f"：淨營收 {current.net_sales} TWD（證據 {current.evidence_id}）。"
    if plan.intent == "comparison":
        if previous is None or not has_observations(previous) or Decimal(previous.net_sales) == 0:
            result.answer += "\n比較期間缺少有效非零基期，不計算成長率。"
            return "insufficient_data", result
        growth = ((Decimal(current.net_sales) - Decimal(previous.net_sales)) / Decimal(previous.net_sales)
                  * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        result.growth_percent = str(growth)
        result.answer += f"\n比較期間淨營收 {previous.net_sales} TWD，變化率 {growth}%（證據 {previous.evidence_id}）。"
    return "completed", result


def build_graph(repo, registry, provider, run, settings):
    request = RunCreate.model_validate(run["request"])
    user_id = run["owner_id"]

    def authorized():
        check_deadline(run)
        repo.touch(run)
        registry.principal(user_id, request)

    def model_node(state):
        authorized()
        # Conservative input estimate (UTF-8 bytes + overhead), not exact provider tokenization.
        estimated = len(request.question.encode()) + len(INSTRUCTIONS.encode()) + 256 + settings.agent_max_output_tokens
        for i in range(settings.agent_model_calls):
            authorized()
            repo.reserve_model(run, estimated)
            try:
                with span("agent.classify"):
                    result = provider.classify(request.question, min(settings.agent_model_timeout, remaining(run)))
                plan = Plan.model_validate(result.plan)
                repo.add_usage(run, result.input_tokens, result.output_tokens)
                MODEL_CALLS.labels("ok").inc()
                TOKENS.labels("input").inc(result.input_tokens)
                TOKENS.labels("output").inc(result.output_tokens)
                repo.save_checkpoint(run, "planned", {"plan": plan.model_dump()})
                return {"stage": "planned", "plan": plan.model_dump()}
            except ProviderError as exc:
                MODEL_CALLS.labels("retryable" if exc.retryable else "error").inc()
                delay = max(exc.retry_after or 0, random.uniform(0, min(2.0, 0.25 * 2**i)))
                if not exc.retryable or i+1 == settings.agent_model_calls or delay >= remaining(run):
                    raise
                time.sleep(delay)
        raise ProviderError("MODEL_BUDGET")

    def get_period(period):
        authorized()  # Revalidate before using cached evidence too.
        existing = repo.get_evidence(run, period)
        if existing is not None:
            result = Evidence.model_validate(existing)
        else:
            start = time.monotonic()
            try:
                with span("agent.get_sales"):
                    result = registry.run("get_sales", owner_id=user_id, run_id=run["run_id"],
                                          request=request, period=period)
                TOOLS.labels("ok").inc()
            except Exception:
                TOOLS.labels("error").inc()
                raise
            finally:
                TOOL_SECONDS.observe(time.monotonic() - start)
            authorized()
            repo.save_evidence(run, result)
        expected = (request.start, request.end) if period == "current" else (request.compare_start, request.compare_end)
        if (result.store_id != request.store_id or result.period != period or
                (result.start, result.end) != expected):
            raise ValueError("Evidence scope mismatch")
        return result

    def query_node(state):
        authorized()
        plan = Plan.model_validate(state["plan"])
        if plan.tool == "get_sales":
            get_period("current")
            if plan.intent == "comparison" and request.compare_start is not None:
                get_period("previous")
        repo.save_checkpoint(run, "queried", {"plan": plan.model_dump()})
        return {"stage": "queried"}

    def render_node(state):
        authorized()
        plan = Plan.model_validate(state["plan"])
        evidence = []
        if plan.tool == "get_sales":
            evidence.append(get_period("current"))
            if plan.intent == "comparison" and request.compare_start is not None:
                evidence.append(get_period("previous"))
        status, result = render(plan, evidence, repo.preference(user_id))
        authorized()
        return {"status": status, "result": result.model_dump(mode="json")}

    def route(state):
        return {"planned": "query", "queried": "render"}.get(state.get("stage"), "model")

    graph = StateGraph(State)
    graph.add_node("model", model_node)
    graph.add_node("query", query_node)
    graph.add_node("render", render_node)
    graph.add_conditional_edges(START, route, {"model": "model", "query": "query", "render": "render"})
    graph.add_edge("model", "query")
    graph.add_edge("query", "render")
    graph.add_edge("render", END)
    return graph.compile()
