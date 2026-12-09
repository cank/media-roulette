"""Database tables.

    Album ──< AlbumAppearance >── Source      (an album can be on many lists)
    Album ──< Pick                            (each time it was pulled + its rating)
"""

from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Album(Base):
    __tablename__ = "albums"
    # Same name + same year is one album. (SQLite treats NULL years as distinct here; the
    # importer's matching rules in services/matching.py handle unknown years.)
    __table_args__ = (Index("uq_albums_match_key_year", "match_key", "release_year", unique=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    artist: Mapped[str] = mapped_column(String(300))
    title: Mapped[str] = mapped_column(String(300))
    release_year: Mapped[int | None] = mapped_column(Integer)
    # Normalized "artist|title" so the same album from different lists merges into one row.
    # Not unique on its own: artists sometimes reuse a title (see services/matching.py).
    match_key: Mapped[str] = mapped_column(String(700), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    appearances: Mapped[list["AlbumAppearance"]] = relationship(
        back_populates="album", cascade="all, delete-orphan", lazy="selectin"
    )
    picks: Mapped[list["Pick"]] = relationship(
        back_populates="album", cascade="all, delete-orphan", lazy="selectin"
    )


class Source(Base):
    """One web page / list that albums were imported from."""

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(String(2000), unique=True, index=True)
    site_name: Mapped[str] = mapped_column(String(200))  # e.g. "pitchfork.com"
    list_title: Mapped[str] = mapped_column(String(500))  # e.g. "The 50 Best Albums of 2025"
    list_year: Mapped[int | None] = mapped_column(Integer)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    appearances: Mapped[list["AlbumAppearance"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )


class AlbumAppearance(Base):
    """An album's entry on a particular list, with its rank there (if the list is ranked)."""

    __tablename__ = "album_appearances"
    __table_args__ = (UniqueConstraint("album_id", "source_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    album_id: Mapped[int] = mapped_column(ForeignKey("albums.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    rank: Mapped[int | None] = mapped_column(Integer)

    album: Mapped[Album] = relationship(back_populates="appearances")
    source: Mapped[Source] = relationship(back_populates="appearances", lazy="joined")


class Pick(Base):
    """A time the user pulled an album and went to listen to it.

    `rating` stays NULL until they come back and answer the thumbs up/down prompt;
    `skipped_at` is set if they dismiss the prompt instead.
    """

    __tablename__ = "picks"
    __table_args__ = (CheckConstraint("rating IN (-1, 1)", name="rating_is_thumb"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    album_id: Mapped[int] = mapped_column(ForeignKey("albums.id", ondelete="CASCADE"), index=True)
    service: Mapped[str | None] = mapped_column(String(50))  # "spotify", "copy", ...
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    rating: Mapped[int | None] = mapped_column(Integer)  # 1 = thumbs up, -1 = thumbs down
    rated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    skipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    album: Mapped[Album] = relationship(back_populates="picks", lazy="joined")
