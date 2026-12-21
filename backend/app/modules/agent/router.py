from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response

from app.core.config import get_settings
from app.core.database import get_engine
from app.core.errors import DomainError, ErrorEnvelope
from app.modules.analytics.service import require_permission, require_store
from app.modules.identity.dependencies import get_current_user
from app.modules.identity.schemas import Principal

from .repository import RuntimeRepository
from .schemas import ConversationRead, Preference, RunCreate, RunRead

router = APIRouter(tags=["agent"], responses={401: {"model": ErrorEnvelope}, 403: {"model": ErrorEnvelope},
                                           404: {"model": ErrorEnvelope}, 409: {"model": ErrorEnvelope},
                                           429: {"model": ErrorEnvelope}})


def runtime_repository(settings=Depends(get_settings)):
    return RuntimeRepository(get_engine("runtime"), settings)


def public_run(row):
    # Never echo question, payload hashes, owner, idempotency key or claim tokens.
    return RunRead(**{name: row[name] for name in RunRead.model_fields})


@router.post("/conversations", response_model=ConversationRead, status_code=201)
def conversation(user: Principal = Depends(get_current_user), repo=Depends(runtime_repository)):
    require_permission(user, "sales:read")
    return repo.create_conversation(user.user_id)


@router.post("/agent/runs", status_code=202, response_model=RunRead)
def submit(body: RunCreate, response: Response,
           key: str = Header(alias="Idempotency-Key", min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9._:-]+$"),
           user: Principal = Depends(get_current_user), repo=Depends(runtime_repository)):
    require_permission(user, "sales:read")
    require_store(user, body.store_id)
    row = repo.create_run(user.user_id, body, key)
    response.headers["Location"] = f"/api/v1/agent/runs/{row['run_id']}"
    return public_run(row)


@router.get("/agent/runs/{run_id}", response_model=RunRead)
def get_run(run_id: UUID, user: Principal = Depends(get_current_user), repo=Depends(runtime_repository)):
    require_permission(user, "sales:read")
    row = repo.get_run(user.user_id, run_id)
    if row is None:
        raise DomainError("NOT_FOUND", "Resource not found", 404)
    require_store(user, row["store_id"])
    return public_run(row)


@router.get("/agent/preferences", response_model=Preference)
def get_preference(user: Principal = Depends(get_current_user), repo=Depends(runtime_repository)):
    require_permission(user, "sales:read")
    return Preference(report_format=repo.preference(user.user_id))


@router.put("/agent/preferences", response_model=Preference)
def set_preference(body: Preference, user: Principal = Depends(get_current_user), repo=Depends(runtime_repository)):
    require_permission(user, "sales:read")
    repo.set_preference(user.user_id, body.report_format)
    return body


@router.delete("/agent/preferences", status_code=204)
def delete_preference(user: Principal = Depends(get_current_user), repo=Depends(runtime_repository)):
    require_permission(user, "sales:read")
    repo.delete_preference(user.user_id)
    return Response(status_code=204)
