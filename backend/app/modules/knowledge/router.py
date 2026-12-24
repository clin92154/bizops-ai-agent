import asyncio
from fastapi import APIRouter, Depends
from starlette.concurrency import run_in_threadpool
from sqlalchemy import text
from app.core.database import get_engine
from app.core.errors import forbidden
from app.modules.analytics.service import require_permission, require_store
from app.modules.identity.dependencies import get_current_user, get_identity_repository
from .contracts import Answer, Consult
from .client import invoke

router = APIRouter(tags=["knowledge"])


def authorize(user, store):
    if user is None:
        raise forbidden()
    require_permission(user, "sales:read")
    require_store(user, store)


def confirm(uid, store, results):
    authorize(get_identity_repository().principal(uid), store)
    for result in results.values():
        if result.status == "forbidden":
            raise forbidden()
        if result.passages:
            with get_engine("reader").begin() as db:
                db.execute(text("SELECT set_config('bizops.sop_store',:s,true)"), {"s": str(store)})
                for item in result.passages:
                    row = db.execute(
                        text("""SELECT source,passage FROM knowledge.documents d
                        JOIN knowledge.chunks c ON c.doc=d.id AND c.rev=d.active
                        WHERE d.id=:doc AND c.rev=:rev AND c.seq=:seq AND d.store_id=:store_id"""),
                        item.model_dump(),
                    ).first()
                    if not row or tuple(row) != (item.source, item.passage):
                        raise forbidden()


def render(results):
    lines = []
    for kind, r in results.items():
        if r.status != "ok":
            lines.append(
                ("營收" if kind == "sales" else "SOP") + ("查無資料" if r.status == "no_data" else "暫時無法查詢")
            )
        elif kind == "sales":
            lines.append(f"淨營收 {r.sales.net_sales} TWD（來源 get_sales）")
        else:
            lines.append(
                "SOP 原文見 evidence.sop.passages，引用 " + ", ".join(f"#{p.doc}/v{p.rev}/{p.seq}" for p in r.passages)
            )
    success = sum(r.status == "ok" for r in results.values())
    status = (
        "completed"
        if success == len(results)
        else "partial"
        if success
        else ("insufficient_data" if all(r.status == "no_data" for r in results.values()) else "unavailable")
    )
    return Answer(status=status, answer="。".join(lines), evidence=results)


@router.post("/agent/consult")
async def consult(body: Consult, user=Depends(get_current_user)) -> Answer:
    authorize(user, body.store_id)
    kinds = ["sales", "sop"] if body.mode == "both" else [body.mode]
    values = await asyncio.gather(*(invoke(user.user_id, body, k) for k in kinds))
    results = dict(zip(kinds, values))
    await run_in_threadpool(confirm, user.user_id, body.store_id, results)
    return render(results)
