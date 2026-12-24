import logging
import time
import uuid
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from app.core.errors import DomainError, ErrorEnvelope
from app.core.database import get_engine
from app.modules.identity.router import router as identity_router
from app.modules.analytics.router import router as analytics_router

from app.modules.agent.router import router as agent_router
from app.modules.knowledge.router import router as knowledge_router

log = logging.getLogger("uvicorn.error")
app = FastAPI(title="BizOps AI RAG and MCP Foundation", version="0.4.0",
              responses={422: {"model": ErrorEnvelope}, 500: {"model": ErrorEnvelope},
                         503: {"model": ErrorEnvelope}})
app.include_router(identity_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(knowledge_router, prefix="/api/v1")


@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex
    start = time.monotonic()
    try:
        response = await call_next(request)
    except Exception as exc:
        log.error("unexpected_failure request_id=%s type=%s", request.state.request_id, type(exc).__name__)
        response = error_response(request, 500, "INTERNAL_ERROR", "Internal server error")
    response.headers["X-Request-ID"] = request.state.request_id
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    route = getattr(request.scope.get("route"), "path", "unmatched")
    # Do not log URL query, body, credentials or DB exceptions with parameters.
    log.info("request_id=%s method=%s route=%s status=%s duration_ms=%.1f",
             request.state.request_id, request.method, route, response.status_code,
             (time.monotonic()-start)*1000)
    return response


def error_response(request, status, code, message):
    rid = getattr(request.state, "request_id", uuid.uuid4().hex)
    headers = {"X-Request-ID": rid, "Cache-Control": "no-store"}
    if status == 401:
        headers["WWW-Authenticate"] = "Bearer"
    return JSONResponse(status_code=status, headers=headers,
                        content={"error": {"code": code, "message": message, "request_id": rid}})


@app.exception_handler(DomainError)
async def domain_error(request, exc):
    return error_response(request, exc.status, exc.code, exc.message)


@app.exception_handler(StarletteHTTPException)
async def http_error(request, exc):
    response = error_response(request, exc.status_code, f"HTTP_{exc.status_code}",
                              "Resource not found" if exc.status_code == 404 else "Request rejected")
    if exc.headers and "Allow" in exc.headers:
        response.headers["Allow"] = exc.headers["Allow"]
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Pydantic errors can contain raw input (including passwords); never echo it.
    return error_response(request, 422, "VALIDATION_ERROR", "Invalid request fields")


@app.exception_handler(SQLAlchemyError)
async def database_error(request, exc):
    log.error("database_failure request_id=%s type=%s", request.state.request_id, type(exc).__name__)
    return error_response(request, 503, "DATABASE_UNAVAILABLE", "Database operation unavailable")


@app.get("/health/live", tags=["health"])
def live():
    return {"status": "alive"}


@app.get("/health/ready", tags=["health"])
def ready():
    try:
        for role, query in [("identity", "SELECT user_id FROM identity.users LIMIT 0"),
                            ("reader", "SELECT store_id FROM business.stores LIMIT 0"),
                            ("runtime", "SELECT run_id FROM runtime.runs LIMIT 0")]:
            with get_engine(role).connect() as conn:
                conn.execute(text(query))
    except Exception:
        # Do not expose DB config or infrastructure details in health responses.
        raise DomainError("NOT_READY", "Required database resources unavailable", 503) from None
    return {"status": "ready"}
