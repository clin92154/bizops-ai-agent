"""Separate durable worker process: claim, reauthorize, invoke graph, fence terminal write."""
import logging
import signal
import threading

from prometheus_client import start_http_server

from app.core.config import RuntimeSettings
from app.core.database import build_engine
from app.core.errors import DomainError
from app.modules.analytics.repository import AnalyticsRepository
from app.modules.analytics.service import AnalyticsService
from app.modules.identity.repository import IdentityRepository

from .providers import ProviderError, make_provider
from .repository import LostClaim, RuntimeRepository
from .schemas import RunCreate
from .telemetry import CLAIMS, DURATION, RUNS, configure_tracing, span
from .tools import ToolRegistry
from .workflow import build_graph

log = logging.getLogger("bizops.worker")


def record_terminal(row):
    RUNS.labels(row["status"]).inc()
    DURATION.observe(max(0, (row["finished_at"] - row["created_at"]).total_seconds()))
    log.info("agent_terminal run_id=%s status=%s attempt=%s", row["run_id"], row["status"], row["attempt"])


class Worker:
    def __init__(self, repo, registry, provider, settings):
        self.repo, self.registry, self.provider, self.settings = repo, registry, provider, settings

    def tick(self):
        for expired in self.repo.expire():
            record_terminal(expired)
        run = self.repo.claim()
        if run is None:
            return False
        CLAIMS.labels("new" if run["attempt"] == 1 else "reclaim").inc()
        try:
            with span("agent.run"):
                request = RunCreate.model_validate(run["request"])
                self.registry.principal(run["owner_id"], request)
                cp = self.repo.checkpoint(run)
                initial = {"stage": cp["stage"], **cp["state"]} if cp else {"stage": "new"}
                graph = build_graph(self.repo, self.registry, self.provider, run, self.settings)
                result = graph.invoke(initial, config={"recursion_limit": 8})
                self.registry.principal(run["owner_id"], request)
                row = self.repo.finish(run, result["status"], result["result"])
        except LostClaim:
            return True  # Fenced: never publish an obsolete worker's result.
        except DomainError as exc:
            status = "forbidden" if exc.status == 403 else "timed_out" if exc.code == "RUN_EXPIRED" else "failed"
            row = self._failure(run, status, exc.code)
        except ProviderError as exc:
            row = self._failure(run, "failed", exc.code)
        except Exception as exc:
            log.error("agent_failure run_id=%s type=%s", run["run_id"], type(exc).__name__)
            row = self._failure(run, "failed", "AGENT_ERROR")
        if row is not None:
            record_terminal(row)
        return True

    def _failure(self, run, status, code):
        try:
            return self.repo.finish(run, status, error=code)
        except LostClaim:
            return None


def make_worker(settings):
    repo = RuntimeRepository(build_engine(settings, "runtime"), settings)
    registry = ToolRegistry(AnalyticsService(AnalyticsRepository(build_engine(settings, "reader"))),
                            IdentityRepository(build_engine(settings, "identity")))
    return Worker(repo, registry, make_provider(settings), settings)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = RuntimeSettings()
    worker = make_worker(settings)
    trace_provider = configure_tracing(settings)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    # Internal Compose network; no host port published.
    start_http_server(9100)
    try:
        while not stop.is_set():
            try:
                if not worker.tick():
                    stop.wait(settings.agent_poll_seconds)
            except Exception as exc:
                log.error("worker_tick_failure type=%s", type(exc).__name__)
                stop.wait(2)
    finally:
        if trace_provider is not None:
            trace_provider.shutdown()


if __name__ == "__main__":
    main()
