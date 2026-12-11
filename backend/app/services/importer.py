"""Save reviewed list entries, merging items that already exist from other lists."""

from urllib.parse import urlparse

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..genres import normalize_genre, resolve
from ..media_types import media_type
from ..models import Appearance, MediaItem, Source
from ..normalize import clean_text, match_key
from ..schemas import ImportRequest
from .matching import find_item


def import_list(db: Session, req: ImportRequest) -> tuple[Source, int, int]:
    """Create or replace a list. Re-importing a URL makes the list match `req.entries` exactly."""
    url = str(req.url)
    source = db.scalar(select(Source).where(Source.url == url))
    if source is None:
        source = Source(url=url, kind=req.kind, site_name="", list_title="")
        db.add(source)
    elif source.kind != req.kind:
        raise HTTPException(409, f"That list is already imported as {source.kind}s; remove it first to change its kind.")
    source.site_name = clean_text(req.site_name or "") or (urlparse(url).hostname or url).removeprefix("www.")
    source.list_title = clean_text(req.list_title)
    source.list_year = req.list_year
    has_fiction = media_type(req.kind).has_fiction
    source.genre = normalize_genre(req.list_genre)
    source.fiction = req.list_fiction if has_fiction else None
    db.flush()

    model = MediaItem.class_for(req.kind)
    previous = {a.item_id: a for a in source.appearances}
    kept: set[int] = set()
    created = matched = 0

    for entry in req.entries:
        creator, title = clean_text(entry.creator), clean_text(entry.title)
        if not creator or not title:
            continue
        key = match_key(creator, title)
        genre, fiction = resolve(has_fiction, entry.genre, entry.fiction, req.list_genre, req.list_fiction)

        item = find_item(db, req.kind, key, entry.release_year)
        if item is None:
            item = model(
                creator=creator, title=title, release_year=entry.release_year, genre=genre, fiction=fiction, match_key=key
            )
            db.add(item)
            db.flush()
            created += 1
        elif item.id in kept:  # same item listed twice in one list
            continue
        else:
            matched += 1
            # Fill in what the item didn't know; never overwrite what it did (or what you set).
            if item.release_year is None and entry.release_year:
                item.release_year = entry.release_year
            if item.genre is None:
                item.genre = genre
            if item.fiction is None:
                item.fiction = fiction
        kept.add(item.id)

        app = previous.get(item.id)
        if app is None:
            db.add(Appearance(item_id=item.id, source_id=source.id, rank=entry.rank))
        else:
            app.rank = entry.rank

    # Entries no longer on the list.
    dropped = [iid for iid in previous if iid not in kept]
    for iid in dropped:
        db.delete(previous[iid])
    db.flush()
    remove_orphans(db, dropped)

    db.commit()
    db.refresh(source)
    return source, created, matched


def remove_orphans(db: Session, item_ids: list[int]) -> None:
    """Delete items that are on no list any more, unless the user has logged them."""
    if not item_ids:
        return
    orphans = db.scalars(
        select(MediaItem).where(
            MediaItem.id.in_(item_ids),
            ~MediaItem.appearances.any(),
            ~MediaItem.entries.any(),
        )
    ).all()
    for item in orphans:
        db.delete(item)
