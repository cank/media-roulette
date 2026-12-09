"""Save reviewed list entries, merging albums that already exist from other lists."""

from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Album, AlbumAppearance, Source
from ..normalize import clean_text, match_key
from ..schemas import ImportRequest


def import_list(db: Session, req: ImportRequest) -> tuple[Source, int, int]:
    url = str(req.url)
    source = db.scalar(select(Source).where(Source.url == url))
    if source is None:
        source = Source(url=url, site_name="", list_title="")
        db.add(source)
    source.site_name = clean_text(req.site_name or "") or (urlparse(url).hostname or url).removeprefix("www.")
    source.list_title = clean_text(req.list_title)
    source.list_year = req.list_year
    db.flush()

    existing_apps = {a.album_id: a for a in source.appearances}
    created = matched = 0
    seen_keys: set[str] = set()

    for entry in req.entries:
        artist, title = clean_text(entry.artist), clean_text(entry.title)
        if not artist or not title:
            continue
        key = match_key(artist, title)
        if key in seen_keys:  # duplicate line within one list
            continue
        seen_keys.add(key)

        album = db.scalar(select(Album).where(Album.match_key == key))
        if album is None:
            album = Album(artist=artist, title=title, release_year=entry.release_year, match_key=key)
            db.add(album)
            db.flush()
            created += 1
        else:
            matched += 1
            if album.release_year is None and entry.release_year:
                album.release_year = entry.release_year

        app = existing_apps.get(album.id)
        if app is None:
            app = AlbumAppearance(album_id=album.id, source_id=source.id, rank=entry.rank)
            db.add(app)
            existing_apps[album.id] = app
        else:
            app.rank = entry.rank

    db.commit()
    db.refresh(source)
    return source, created, matched
