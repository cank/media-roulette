"""Database tables.

    MediaItem ──< Appearance >── Source       (an item can be on many lists)
    MediaItem ──< LogEntry                    (each listen/read: date, rating, review)
    MediaItem ──< Pick ──? LogEntry           (each time it was pulled; the entry it led to)

MediaItem is one table for every kind of media (albums, books, …), told apart by `kind`
(single-table inheritance). Album and Book are its subclasses; what differs between kinds
that isn't a column — words, services — lives in media_types.py.

Schema changes are applied with Alembic migrations (backend/alembic/). After editing a model,
run `make migration MSG="..."` and review the generated file; tests/test_migrations.py fails
if models and migrations disagree.
"""

from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base
from .media_types import BOOKS, MUSIC


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MediaItem(Base):
    """An album, a book, … — anything that can be on a year-end list and be logged."""

    __tablename__ = "media_items"
    # Same kind + same name + same year is one item. (SQLite treats NULL years as distinct
    # here; the importer's matching rules in services/matching.py handle unknown years.)
    __table_args__ = (
        Index("uq_media_items_kind_match_key_year", "kind", "match_key", "release_year", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)  # "album", "book", …
    creator: Mapped[str] = mapped_column(String(300))  # artist, author, director, …
    title: Mapped[str] = mapped_column(String(300))
    release_year: Mapped[int | None] = mapped_column(Integer)
    genre: Mapped[str | None] = mapped_column(String(100), index=True)  # "Literary fiction", "Hip-hop"
    fiction: Mapped[bool | None] = mapped_column(Boolean)  # books only (MediaType.has_fiction); None = unknown
    # Normalized "creator|title" so the same item from different lists merges into one row.
    # Not unique on its own: creators sometimes reuse a title (see services/matching.py).
    match_key: Mapped[str] = mapped_column(String(700), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    appearances: Mapped[list["Appearance"]] = relationship(
        back_populates="item", cascade="all, delete-orphan", lazy="selectin"
    )
    entries: Mapped[list["LogEntry"]] = relationship(
        back_populates="item", cascade="all, delete-orphan", lazy="selectin"
    )
    picks: Mapped[list["Pick"]] = relationship(
        back_populates="item", cascade="all, delete-orphan", lazy="selectin"
    )

    __mapper_args__ = {"polymorphic_on": "kind"}

    @classmethod
    def class_for(cls, kind: str) -> type["MediaItem"]:
        """The subclass that stores `kind` (so new rows get the right polymorphic identity)."""
        mapper = cls.__mapper__.polymorphic_map.get(kind)
        if mapper is None:
            raise ValueError(f"unknown media kind {kind!r}")
        return mapper.class_


class Album(MediaItem):
    __mapper_args__ = {"polymorphic_identity": MUSIC.kind}


class Book(MediaItem):
    __mapper_args__ = {"polymorphic_identity": BOOKS.kind}


class Source(Base):
    """One web page / list that items were imported from. A list holds one kind of media."""

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)
    url: Mapped[str] = mapped_column(String(2000), unique=True, index=True)
    site_name: Mapped[str] = mapped_column(String(200))  # e.g. "pitchfork.com"
    list_title: Mapped[str] = mapped_column(String(500))  # e.g. "The 50 Best Albums of 2025"
    list_year: Mapped[int | None] = mapped_column(Integer)
    # What the whole list covers, e.g. "Top 10 Crime Fiction Books" -> Crime fiction, fiction.
    # Entries without their own genre / fiction take these when imported.
    genre: Mapped[str | None] = mapped_column(String(100))
    fiction: Mapped[bool | None] = mapped_column(Boolean)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    appearances: Mapped[list["Appearance"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )


class Appearance(Base):
    """An item's entry on a particular list, with its rank there (if the list is ranked)."""

    __tablename__ = "appearances"
    __table_args__ = (UniqueConstraint("item_id", "source_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("media_items.id", ondelete="CASCADE"), index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    rank: Mapped[int | None] = mapped_column(Integer)

    item: Mapped[MediaItem] = relationship(back_populates="appearances")
    source: Mapped[Source] = relationship(back_populates="appearances", lazy="joined")


class LogEntry(Base):
    """One listen / read, Letterboxd-diary style: when, a rating, a review.

    `rating` is one of "loved", "liked", "disliked", or NULL. Everything except the item is
    optional: logging an item with no rating and no text still counts as "listened"/"read".
    """

    __tablename__ = "log_entries"
    __table_args__ = (
        CheckConstraint("rating IS NULL OR rating IN ('loved', 'liked', 'disliked')", name="rating_tier"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("media_items.id", ondelete="CASCADE"), index=True)
    consumed_on: Mapped[date | None] = mapped_column(Date, index=True)  # the day you listened / read
    rating: Mapped[str | None] = mapped_column(String(10))
    review: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    item: Mapped[MediaItem] = relationship(back_populates="entries", lazy="joined")
    pick: Mapped["Pick | None"] = relationship(back_populates="entry", uselist=False)


class Pick(Base):
    """A time the user pulled an item and went off to listen to / read it.

    It stays "pending" (the app asks about it when you come back) until it is either turned
    into a LogEntry (`entry_id`) or dismissed (`skipped_at`).
    """

    __tablename__ = "picks"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("media_items.id", ondelete="CASCADE"), index=True)
    service: Mapped[str | None] = mapped_column(String(50))  # "spotify", "copy", ...
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    entry_id: Mapped[int | None] = mapped_column(
        ForeignKey("log_entries.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    skipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    item: Mapped[MediaItem] = relationship(back_populates="picks", lazy="joined")
    entry: Mapped[LogEntry | None] = relationship(back_populates="pick", lazy="joined")

    @property
    def pending(self) -> bool:
        return self.entry_id is None and self.skipped_at is None
