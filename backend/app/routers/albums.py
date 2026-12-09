from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Album, AlbumAppearance, Pick
from ..normalize import clean_text, match_key
from ..schemas import AlbumOut, AlbumPage, AlbumUpdate
from ..serializers import album_out
from ..services.matching import find_conflict

router = APIRouter(prefix="/api/albums", tags=["albums"])

RatedFilter = Literal["any", "unrated", "up", "down"]


def _filtered(
    source_id: int | None,
    year: int | None,
    rated: RatedFilter,
    q: str | None = None,
):
    stmt = select(Album)
    if source_id is not None:
        stmt = stmt.where(Album.appearances.any(AlbumAppearance.source_id == source_id))
    if year is not None:
        stmt = stmt.where(Album.release_year == year)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Album.artist.ilike(like), Album.title.ilike(like)))
    if rated == "unrated":
        stmt = stmt.where(~Album.picks.any(Pick.rating.is_not(None)))
    elif rated in ("up", "down"):
        # Use the most recent rating, so changing your mind is respected.
        latest = (
            select(Pick.rating)
            .where(Pick.album_id == Album.id, Pick.rating.is_not(None))
            .order_by(Pick.rated_at.desc())
            .limit(1)
            .scalar_subquery()
        )
        stmt = stmt.where(latest == (1 if rated == "up" else -1))
    return stmt


@router.get("", response_model=AlbumPage)
def list_albums(
    q: str | None = None,
    source_id: int | None = None,
    year: int | None = None,
    rated: RatedFilter = "any",
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> AlbumPage:
    stmt = _filtered(source_id, year, rated, q)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    albums = db.scalars(stmt.order_by(Album.artist, Album.title).limit(limit).offset(offset)).all()
    return AlbumPage(items=[album_out(a) for a in albums], total=total)


@router.get("/random", response_model=AlbumOut)
def random_album(
    source_id: int | None = None,
    year: int | None = None,
    include_rated: bool = False,
    exclude_id: int | None = Query(None, description="Don't return this album (for 'pull again')"),
    db: Session = Depends(get_db),
) -> AlbumOut:
    stmt = _filtered(source_id, year, "any" if include_rated else "unrated")
    if exclude_id is not None:
        stmt = stmt.where(Album.id != exclude_id)
    album = db.scalar(stmt.order_by(func.random()).limit(1))
    if album is None and exclude_id is not None:  # only one candidate left
        album = db.scalar(_filtered(source_id, year, "any" if include_rated else "unrated").limit(1))
    if album is None:
        raise HTTPException(404, "No albums match. Import a list, or include albums you've already rated.")
    return album_out(album)


@router.get("/years", response_model=list[int])
def years(db: Session = Depends(get_db)) -> list[int]:
    rows = db.scalars(
        select(Album.release_year).where(Album.release_year.is_not(None)).distinct().order_by(Album.release_year.desc())
    )
    return list(rows)


@router.get("/{album_id}", response_model=AlbumOut)
def get_album(album_id: int, db: Session = Depends(get_db)) -> AlbumOut:
    album = db.get(Album, album_id)
    if album is None:
        raise HTTPException(404, "Album not found")
    return album_out(album)


@router.patch("/{album_id}", response_model=AlbumOut)
def update_album(album_id: int, body: AlbumUpdate, db: Session = Depends(get_db)) -> AlbumOut:
    album = db.get(Album, album_id)
    if album is None:
        raise HTTPException(404, "Album not found")
    data = body.model_dump(exclude_unset=True)
    if "artist" in data:
        album.artist = clean_text(data["artist"])
    if "title" in data:
        album.title = clean_text(data["title"])
    if "release_year" in data:
        album.release_year = data["release_year"]
    album.match_key = match_key(album.artist, album.title)
    clash = find_conflict(db, album.match_key, album.release_year, exclude_id=album.id)
    if clash:
        db.rollback()
        year = f" ({clash.release_year})" if clash.release_year else ""
        raise HTTPException(409, f"That would duplicate album #{clash.id}{year}")
    db.commit()
    return album_out(album)


@router.delete("/{album_id}", status_code=204)
def delete_album(album_id: int, db: Session = Depends(get_db)) -> None:
    album = db.get(Album, album_id)
    if album is None:
        raise HTTPException(404, "Album not found")
    db.delete(album)
    db.commit()
