"""Deciding whether a list entry is an item we already have.

Kind + creator + title (normalized) is the first test. Release year breaks ties, because
creators do reuse titles: Chanel Beads released two different albums called "Your Day Will
Come" (2024 and 2026). The rules:

  - same name, same year          -> same item
  - same name, either year unknown -> same item (and the known year gets filled in), so lists
                                      without years, such as decade lists, still merge
  - same name, different years    -> different items

Kinds never merge: a book and an album with the same creator and title are different things.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import MediaItem


def find_item(db: Session, kind: str, key: str, year: int | None) -> MediaItem | None:
    candidates = db.scalars(select(MediaItem).where(MediaItem.kind == kind, MediaItem.match_key == key)).all()
    if not candidates:
        return None
    if year is None:
        # No year to go on: the newest release is the likeliest meaning.
        return max(candidates, key=lambda a: (a.release_year or 0, a.id))
    for item in candidates:
        if item.release_year == year:
            return item
    for item in candidates:
        if item.release_year is None:
            return item
    return None


def find_conflict(db: Session, kind: str, key: str, year: int | None, exclude_id: int) -> MediaItem | None:
    """Another item that an edit to (key, year) would make indistinguishable from this one."""
    stmt = select(MediaItem).where(MediaItem.kind == kind, MediaItem.match_key == key, MediaItem.id != exclude_id)
    stmt = stmt.where(MediaItem.release_year.is_(None) if year is None else MediaItem.release_year == year)
    return db.scalar(stmt)
