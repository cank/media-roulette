from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Appearance, Source
from ..schemas import ImportRequest, ImportResult, Kind, ParsedEntry, ParsePreview, ParseRequest, SourceOut
from ..serializers import source_out
from ..services.importer import import_list, remove_orphans
from ..services.parser import FetchError, parse_page

router = APIRouter(prefix="/api/sources", tags=["sources"])


@router.post("/preview", response_model=ParsePreview)
def preview(req: ParseRequest) -> ParsePreview:
    """Fetch (or take pasted) page content and return the items found, without saving."""
    try:
        result = parse_page(str(req.url), req.content, kind=req.kind)
    except FetchError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return ParsePreview(
        url=result.url,
        kind=req.kind,
        site_name=result.site_name,
        list_title=result.list_title,
        list_year=result.list_year,
        list_genre=result.list_genre,
        list_fiction=result.list_fiction,
        strategy=result.strategy,
        entries=[
            ParsedEntry(
                creator=e.creator[:300],
                title=e.title[:300],
                rank=e.rank,
                release_year=e.release_year,
                genre=e.genre,
                fiction=e.fiction,
            )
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
        items_created=created,
        items_matched=matched,
    )


@router.get("", response_model=list[SourceOut])
def list_sources(kind: Kind | None = None, db: Session = Depends(get_db)) -> list[SourceOut]:
    counts = dict(db.execute(select(Appearance.source_id, func.count()).group_by(Appearance.source_id)).all())
    stmt = select(Source).order_by(Source.imported_at.desc())
    if kind is not None:
        stmt = stmt.where(Source.kind == kind)
    sources = db.scalars(stmt).all()
    return [source_out(s, counts.get(s.id, 0)) for s in sources]


@router.delete("/{source_id}", status_code=204)
def delete_source(source_id: int, db: Session = Depends(get_db)) -> None:
    """Remove a list. Items left on no list are removed too, unless you've logged them."""
    source = db.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "Source not found")
    item_ids = [a.item_id for a in source.appearances]
    db.delete(source)
    db.flush()
    remove_orphans(db, item_ids)
    db.commit()
