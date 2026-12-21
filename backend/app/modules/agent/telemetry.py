"""Bounded metric labels and optional OTLP trace export. Never attach prompt/result/identity."""
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode
from prometheus_client import Counter, Histogram

RUNS = Counter("bizops_agent_terminal_runs_total", "Terminal runs recorded by worker", ["status"])
DURATION = Histogram("bizops_agent_run_duration_seconds", "Accepted-to-terminal seconds",
                     buckets=(1, 2, 4, 8, 10, 20, 30, 60, 120, 300, 600))
MODEL_CALLS = Counter("bizops_agent_model_calls_total", "Provider attempts", ["outcome"])
TOKENS = Counter("bizops_agent_model_tokens_total", "Reported provider usage", ["direction"])
TOOLS = Counter("bizops_agent_tool_calls_total", "Fixed tool calls", ["outcome"])
TOOL_SECONDS = Histogram("bizops_agent_tool_duration_seconds", "Tool duration")
CLAIMS = Counter("bizops_agent_claims_total", "Worker claims", ["type"])


def configure_tracing(settings):
    if not settings.otel_exporter_otlp_traces_endpoint:
        return None
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource
    provider = TracerProvider(resource=Resource.create({"service.name": "bizops-agent-worker"}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(
        endpoint=settings.otel_exporter_otlp_traces_endpoint, timeout=3)))
    trace.set_tracer_provider(provider)
    return provider


@contextmanager
def span(name):
    tracer = trace.get_tracer("bizops.agent")
    with tracer.start_as_current_span(name, record_exception=False, set_status_on_exception=False) as s:
        try:
            yield s
        except Exception:
            s.set_status(Status(StatusCode.ERROR))
            raise
