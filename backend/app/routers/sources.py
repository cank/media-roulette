from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Album, AlbumAppearance, Pick, Source
from ..schemas import ImportRequest, ImportResult, ParsedEntry, ParsePreview, ParseRequest, SourceOut
from ..serializers import source_out
from ..services.importer import import_list
from ..services.parser import FetchError, parse_page

router = APIRouter(prefix="/api/sources", tags=["sources"])


@router.post("/preview", response_model=ParsePreview)
def preview(req: ParseRequest) -> ParsePreview:
    """Fetch (or take pasted) page content and return the albums found, without saving."""
    try:
        result = parse_page(str(req.url), req.content)
    except FetchError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return ParsePreview(
        url=result.url,
        site_name=result.site_name,
        list_title=result.list_title,
        list_year=result.list_year,
        strategy=result.strategy,
        entries=[
            ParsedEntry(artist=e.artist[:300], title=e.title[:300], rank=e.rank, release_year=e.release_year)
            for e in result.entries
        ],
        warnings=result.warnings,
    )


@router.post("", response_model=ImportResult, status_code=201)
def save(req: ImportRequest, db: Session = Depends(get_db)) -> ImportResult:
    """Save a reviewed list. Re-saving the same URL updates that list in place."""
    source, created, matched = import_list(db, req)
    return ImportResult(
        source=source_out(source, len(source.appearances)),
        albums_created=created,
        albums_matched=matched,
    )


@router.get("", response_model=list[SourceOut])
def list_sources(db: Session = Depends(get_db)) -> list[SourceOut]:
    counts = dict(
        db.execute(select(AlbumAppearance.source_id, func.count()).group_by(AlbumAppearance.source_id)).all()
    )
    sources = db.scalars(select(Source).order_by(Source.imported_at.desc())).all()
    return [source_out(s, counts.get(s.id, 0)) for s in sources]


@router.delete("/{source_id}", status_code=204)
def delete_source(source_id: int, db: Session = Depends(get_db)) -> None:
    """Remove a list. Albums left on no list are removed too, unless you've already rated them."""
    source = db.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "Source not found")
    album_ids = [a.album_id for a in source.appearances]
    db.delete(source)
    db.flush()
    orphans = db.scalars(
        select(Album).where(
            Album.id.in_(album_ids),
            ~Album.appearances.any(),
            ~Album.picks.any(Pick.rating.is_not(None)),
        )
    ).all()
    for album in orphans:
        db.delete(album)
    db.commit()
