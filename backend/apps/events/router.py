from fastapi import APIRouter, Depends, Query

from backend.apps.auth.auth import require_admin
from backend.apps.events.event_log import event_log

router = APIRouter()


@router.get("/")
async def list_events(
    type: str | None = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    events = event_log.get_events(event_type=type, limit=limit, offset=offset)
    total = event_log.count(event_type=type)
    return {"events": events, "total": total}


@router.delete("/")
async def clear_events(user: dict = Depends(require_admin)):
    event_log.clear()
    return {"status": "cleared"}
