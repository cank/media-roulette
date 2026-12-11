from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..genres import normalize_genre
from ..media_types import media_type
from ..models import Appearance, LogEntry, MediaItem
from ..normalize import clean_text, match_key
from ..schemas import ItemPage, ItemUpdate, Kind, MediaItemOut
from ..serializers import item_out
from ..services.matching import find_conflict

router = APIRouter(prefix="/api/items", tags=["items"])

StatusFilter = Literal["any", "unlogged", "logged", "loved", "liked", "disliked", "unrated"]
SortOrder = Literal["creator", "rating", "recent"]
RATING_ORDER = {"loved": 3, "liked": 2, "disliked": 1}


def _latest_entry_column(column):
    """The given column of the item's most recent log entry (its current rating)."""
    return (
        select(column)
        .where(LogEntry.item_id == MediaItem.id)
        .order_by(LogEntry.consumed_on.is_(None), LogEntry.consumed_on.desc(), LogEntry.id.desc())
        .limit(1)
        .scalar_subquery()
    )


def _filtered(
    kind: str | None,
    source_id: int | None,
    year: int | None,
    status: StatusFilter = "any",
    q: str | None = None,
    genre: str | None = None,
    fiction: bool | None = None,
):
    stmt = select(MediaItem)
    if kind is not None:
        stmt = stmt.where(MediaItem.kind == kind)
    if source_id is not None:
        stmt = stmt.where(MediaItem.appearances.any(Appearance.source_id == source_id))
    if year is not None:
        stmt = stmt.where(MediaItem.release_year == year)
    if genre:
        stmt = stmt.where(MediaItem.genre == normalize_genre(genre))
    if fiction is not None:
        stmt = stmt.where(MediaItem.fiction == fiction)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(MediaItem.creator.ilike(like), MediaItem.title.ilike(like)))
    if status == "unlogged":
        stmt = stmt.where(~MediaItem.entries.any())
    elif status == "logged":
        stmt = stmt.where(MediaItem.entries.any())
    elif status in ("loved", "liked", "disliked"):
        stmt = stmt.where(_latest_entry_column(LogEntry.rating) == status)
    elif status == "unrated":  # logged, but no verdict given
        stmt = stmt.where(MediaItem.entries.any(), _latest_entry_column(LogEntry.rating).is_(None))
    return stmt


def _sorted(stmt, sort: SortOrder):
    if sort == "rating":
        score = case(RATING_ORDER, value=_latest_entry_column(LogEntry.rating), else_=0)
        return stmt.order_by(score.desc(), MediaItem.creator, MediaItem.title)
    if sort == "recent":
        last = select(func.max(LogEntry.consumed_on)).where(LogEntry.item_id == MediaItem.id).scalar_subquery()
        return stmt.order_by(last.is_(None), last.desc(), MediaItem.creator, MediaItem.title)
    return stmt.order_by(MediaItem.creator, MediaItem.title)


@router.get("", response_model=ItemPage)
def list_items(
    kind: Kind | None = None,
    q: str | None = None,
    source_id: int | None = None,
    year: int | None = None,
    genre: str | None = None,
    fiction: bool | None = Query(None, description="Books only: true = fiction, false = nonfiction"),
    status: StatusFilter = "any",
    sort: SortOrder = "creator",
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> ItemPage:
    stmt = _filtered(kind, source_id, year, status, q, genre, fiction)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    items = db.scalars(_sorted(stmt, sort).limit(limit).offset(offset)).all()
    return ItemPage(items=[item_out(a) for a in items], total=total)


@router.get("/random", response_model=MediaItemOut)
def random_item(
    kind: Kind,
    source_id: int | None = None,
    year: int | None = None,
    genre: str | None = None,
    fiction: bool | None = None,
    include_logged: bool = Query(False, description="Also offer items you've already logged"),
    exclude_id: int | None = Query(None, description="Don't return this item (for 'pull again')"),
    db: Session = Depends(get_db),
) -> MediaItemOut:
    status: StatusFilter = "any" if include_logged else "unlogged"
    stmt = _filtered(kind, source_id, year, status, genre=genre, fiction=fiction)
    if exclude_id is not None:
        stmt = stmt.where(MediaItem.id != exclude_id)
    item = db.scalar(stmt.order_by(func.random()).limit(1))
    if item is None and exclude_id is not None:  # only one candidate left
        item = db.scalar(_filtered(kind, source_id, year, status, genre=genre, fiction=fiction).limit(1))
    if item is None:
        mt = media_type(kind)
        raise HTTPException(404, f"No {mt.noun_plural} match. Import a list, or include {mt.noun_plural} you've already logged.")
    return item_out(item)


@router.get("/years", response_model=list[int])
def years(kind: Kind | None = None, db: Session = Depends(get_db)) -> list[int]:
    stmt = select(MediaItem.release_year).where(MediaItem.release_year.is_not(None))
    if kind is not None:
        stmt = stmt.where(MediaItem.kind == kind)
    return list(db.scalars(stmt.distinct().order_by(MediaItem.release_year.desc())))


@router.get("/genres", response_model=list[str])
def genres(kind: Kind | None = None, db: Session = Depends(get_db)) -> list[str]:
    stmt = select(MediaItem.genre).where(MediaItem.genre.is_not(None))
    if kind is not None:
        stmt = stmt.where(MediaItem.kind == kind)
    return list(db.scalars(stmt.distinct().order_by(MediaItem.genre)))


@router.get("/{item_id}", response_model=MediaItemOut)
def get_item(item_id: int, db: Session = Depends(get_db)) -> MediaItemOut:
    item = db.get(MediaItem, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    return item_out(item)


@router.patch("/{item_id}", response_model=MediaItemOut)
def update_item(item_id: int, body: ItemUpdate, db: Session = Depends(get_db)) -> MediaItemOut:
    item = db.get(MediaItem, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    data = body.model_dump(exclude_unset=True)
    if "creator" in data:
        item.creator = clean_text(data["creator"])
    if "title" in data:
        item.title = clean_text(data["title"])
    if "release_year" in data:
        item.release_year = data["release_year"]
    if "genre" in data:
        item.genre = normalize_genre(data["genre"])
    if "fiction" in data:
        if data["fiction"] is not None and not media_type(item.kind).has_fiction:
            raise HTTPException(422, f"{media_type(item.kind).noun_plural.capitalize()} aren't fiction or nonfiction")
        item.fiction = data["fiction"]
    item.match_key = match_key(item.creator, item.title)
    clash = find_conflict(db, item.kind, item.match_key, item.release_year, exclude_id=item.id)
    if clash:
        db.rollback()
        year = f" ({clash.release_year})" if clash.release_year else ""
        raise HTTPException(409, f"That would duplicate {media_type(item.kind).noun} #{clash.id}{year}")
    db.commit()
    return item_out(item)


@router.delete("/{item_id}", status_code=204)
def delete_item(item_id: int, db: Session = Depends(get_db)) -> None:
    item = db.get(MediaItem, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    db.delete(item)
    db.commit()
