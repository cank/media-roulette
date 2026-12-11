"""Log entries: the listening diary (Letterboxd-style).

An entry records one listen / read of an item: the date, a rating (loved / liked / disliked),
and a review. Logging can start from the "welcome back" prompt (then it answers a Pick) or
from anywhere an item is shown, such as the Library.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import LogEntry, MediaItem, Pick
from ..schemas import DiaryEntryOut, DiaryPage, Kind, LogEntryCreate, LogEntryUpdate
from ..serializers import diary_entry_out

router = APIRouter(prefix="/api/entries", tags=["entries"])


def diary_order(stmt):
    """Newest listen first; undated entries last (by creation)."""
    return stmt.order_by(LogEntry.consumed_on.is_(None), LogEntry.consumed_on.desc(), LogEntry.id.desc())


@router.get("", response_model=DiaryPage)
def diary(
    kind: Kind | None = None,
    item_id: int | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> DiaryPage:
    stmt = select(LogEntry)
    if kind is not None:
        stmt = stmt.where(LogEntry.item.has(MediaItem.kind == kind))
    if item_id is not None:
        stmt = stmt.where(LogEntry.item_id == item_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(diary_order(stmt).limit(limit).offset(offset)).all()
    return DiaryPage(items=[diary_entry_out(e) for e in rows], total=total)


@router.post("", response_model=DiaryEntryOut, status_code=201)
def create_entry(body: LogEntryCreate, db: Session = Depends(get_db)) -> DiaryEntryOut:
    item = db.get(MediaItem, body.item_id)
    if item is None:
        raise HTTPException(404, "Item not found")

    pick: Pick | None = None
    if body.pick_id is not None:
        pick = db.get(Pick, body.pick_id)
        if pick is None:
            raise HTTPException(404, "Pick not found")
        if pick.item_id != item.id:
            raise HTTPException(400, "That pick is for a different item")
        if pick.entry_id is not None:
            raise HTTPException(409, "That pick has already been logged")
    else:
        # Logging from the Library while the prompt for this item is pending answers it too.
        pick = db.scalar(
            select(Pick)
            .where(Pick.item_id == item.id, Pick.entry_id.is_(None), Pick.skipped_at.is_(None))
            .order_by(Pick.opened_at.desc())
            .limit(1)
        )

    entry = LogEntry(
        item_id=item.id,
        consumed_on=body.consumed_on,
        rating=body.rating,
        review=body.review.strip(),
    )
    db.add(entry)
    db.flush()
    if pick is not None:
        pick.entry_id = entry.id
        pick.skipped_at = None
    db.commit()
    db.refresh(entry)
    db.refresh(item)
    return diary_entry_out(entry)


@router.get("/{entry_id}", response_model=DiaryEntryOut)
def get_entry(entry_id: int, db: Session = Depends(get_db)) -> DiaryEntryOut:
    entry = db.get(LogEntry, entry_id)
    if entry is None:
        raise HTTPException(404, "Entry not found")
    return diary_entry_out(entry)


@router.patch("/{entry_id}", response_model=DiaryEntryOut)
def update_entry(entry_id: int, body: LogEntryUpdate, db: Session = Depends(get_db)) -> DiaryEntryOut:
    entry = db.get(LogEntry, entry_id)
    if entry is None:
        raise HTTPException(404, "Entry not found")
    data = body.model_dump(exclude_unset=True)
    if "consumed_on" in data:
        entry.consumed_on = data["consumed_on"]
    if "rating" in data:
        entry.rating = data["rating"]
    if "review" in data and data["review"] is not None:
        entry.review = data["review"].strip()
    entry.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(entry)
    db.refresh(entry.item)
    return diary_entry_out(entry)


@router.delete("/{entry_id}", status_code=204)
def delete_entry(entry_id: int, db: Session = Depends(get_db)) -> None:
    entry = db.get(LogEntry, entry_id)
    if entry is None:
        raise HTTPException(404, "Entry not found")
    if entry.pick is not None:
        # Don't resurrect the "how was it?" prompt for a listen the user chose to remove.
        entry.pick.entry_id = None
        entry.pick.skipped_at = entry.pick.skipped_at or datetime.now(timezone.utc)
    db.delete(entry)
    db.commit()
