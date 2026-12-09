"""Deciding whether a list entry is an album we already have.

Artist + title (normalized) is the first test. Release year breaks ties, because artists do
reuse titles: Chanel Beads released two different albums called "Your Day Will Come" (2024 and
2026). The rules:

  - same name, same year          -> same album
  - same name, either year unknown -> same album (and the known year gets filled in), so lists
                                      without years, such as decade lists, still merge
  - same name, different years    -> different albums
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Album


def find_album(db: Session, key: str, year: int | None) -> Album | None:
    candidates = db.scalars(select(Album).where(Album.match_key == key)).all()
    if not candidates:
        return None
    if year is None:
        # No year to go on: the newest release is the likeliest meaning.
        return max(candidates, key=lambda a: (a.release_year or 0, a.id))
    for album in candidates:
        if album.release_year == year:
            return album
    for album in candidates:
        if album.release_year is None:
            return album
    return None


def find_conflict(db: Session, key: str, year: int | None, exclude_id: int) -> Album | None:
    """Another album that an edit to (key, year) would make indistinguishable from this one."""
    stmt = select(Album).where(Album.match_key == key, Album.id != exclude_id)
    stmt = stmt.where(Album.release_year.is_(None) if year is None else Album.release_year == year)
    return db.scalar(stmt)
