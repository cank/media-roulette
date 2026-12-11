"""Picks: 'I went off to listen to / read this', answered later by logging it.

Flow: the client POSTs a pick when the user opens an item in a service (or copies its name).
When the user comes back to the app, the client asks for GET /api/picks/pending and shows the
log dialog; saving it (POST /api/entries with pick_id) resolves the pick. Keeping the pending
pick on the server means the prompt survives a reload, a closed tab, or switching devices.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import MediaItem, Pick
from ..schemas import PickCreate, PickOut
from ..serializers import pick_out

router = APIRouter(prefix="/api/picks", tags=["picks"])


def _pending_q():
    return select(Pick).where(Pick.entry_id.is_(None), Pick.skipped_at.is_(None))


@router.post("", response_model=PickOut, status_code=201)
def create_pick(body: PickCreate, db: Session = Depends(get_db)) -> PickOut:
    item = db.get(MediaItem, body.item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    now = datetime.now(timezone.utc)
    pick = None
    for p in db.scalars(_pending_q()).all():
        if p.item_id == item.id and pick is None:
            pick = p  # opening the same item again: reuse its pending pick
            pick.service = body.service or pick.service
            pick.opened_at = now
        else:
            p.skipped_at = now  # moved on without rating the previous one
    if pick is None:
        pick = Pick(item_id=item.id, service=body.service, opened_at=now)
        db.add(pick)
    db.commit()
    db.refresh(pick)
    return pick_out(pick)


@router.get("/pending", response_model=PickOut | None)
def pending(db: Session = Depends(get_db)) -> PickOut | None:
    pick = db.scalar(_pending_q().order_by(Pick.opened_at.desc()).limit(1))
    return pick_out(pick) if pick else None


@router.post("/{pick_id}/skip", response_model=PickOut)
def skip(pick_id: int, db: Session = Depends(get_db)) -> PickOut:
    pick = db.get(Pick, pick_id)
    if pick is None:
        raise HTTPException(404, "Pick not found")
    if pick.entry_id is None:
        pick.skipped_at = datetime.now(timezone.utc)
        db.commit()
    return pick_out(pick)


@router.get("", response_model=list[PickOut])
def history(limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db)) -> list[PickOut]:
    picks = db.scalars(select(Pick).order_by(Pick.opened_at.desc()).limit(limit)).all()
    return [pick_out(p) for p in picks]
