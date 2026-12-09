"""Save reviewed list entries, merging albums that already exist from other lists."""

from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Album, AlbumAppearance, Pick, Source
from ..normalize import clean_text, match_key
from ..schemas import ImportRequest
from .matching import find_album


def import_list(db: Session, req: ImportRequest) -> tuple[Source, int, int]:
    """Create or replace a list. Re-importing a URL makes the list match `req.entries` exactly."""
    url = str(req.url)
    source = db.scalar(select(Source).where(Source.url == url))
    if source is None:
        source = Source(url=url, site_name="", list_title="")
        db.add(source)
    source.site_name = clean_text(req.site_name or "") or (urlparse(url).hostname or url).removeprefix("www.")
    source.list_title = clean_text(req.list_title)
    source.list_year = req.list_year
    db.flush()

    previous = {a.album_id: a for a in source.appearances}
    kept: set[int] = set()
    created = matched = 0

    for entry in req.entries:
        artist, title = clean_text(entry.artist), clean_text(entry.title)
        if not artist or not title:
            continue
        key = match_key(artist, title)

        album = find_album(db, key, entry.release_year)
        if album is None:
            album = Album(artist=artist, title=title, release_year=entry.release_year, match_key=key)
            db.add(album)
            db.flush()
            created += 1
        elif album.id in kept:  # same album listed twice in one list
            continue
        else:
            matched += 1
            if album.release_year is None and entry.release_year:
                album.release_year = entry.release_year
        kept.add(album.id)

        app = previous.get(album.id)
        if app is None:
            db.add(AlbumAppearance(album_id=album.id, source_id=source.id, rank=entry.rank))
        else:
            app.rank = entry.rank

    # Entries no longer on the list.
    dropped = [aid for aid in previous if aid not in kept]
    for aid in dropped:
        db.delete(previous[aid])
    db.flush()
    remove_orphans(db, dropped)

    db.commit()
    db.refresh(source)
    return source, created, matched


def remove_orphans(db: Session, album_ids: list[int]) -> None:
    """Delete albums that are on no list any more, unless the user has rated them."""
    if not album_ids:
        return
    orphans = db.scalars(
        select(Album).where(
            Album.id.in_(album_ids),
            ~Album.appearances.any(),
            ~Album.picks.any(Pick.rating.is_not(None)),
        )
    ).all()
    for album in orphans:
        db.delete(album)
