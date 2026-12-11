"""Pydantic request/response models (the API contract the web and future mobile apps share)."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, HttpUrl

from .media_types import DEFAULT_KIND, media_type


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _known_kind(v: str) -> str:
    media_type(v)  # raises ValueError for unknown kinds -> 422
    return v


# A media kind: "album", "book", … (see media_types.py).
Kind = Annotated[str, AfterValidator(_known_kind)]

# The one rating scale: three tiers, or no rating at all.
Rating = Literal["loved", "liked", "disliked"]


# ---------- media types ----------


class ServiceSettingOut(BaseModel):
    key: str  # the {placeholder} in url
    label: str
    help: str
    example: str


class ServiceLink(BaseModel):
    id: str
    name: str
    url: str
    # Set when the url has a {key} placeholder only the user can fill (their Libby library).
    setting: ServiceSettingOut | None = None
    # Signing in to this service lets the app open items directly (GET /api/items/{id}/direct/{service}).
    login: bool = False
    login_help: str | None = None  # in /api/media-types only


class MediaTypeOut(BaseModel):
    """Everything the UI needs to present one kind of media."""

    kind: str
    label: str
    noun: str
    noun_plural: str
    creator_label: str
    verb: str
    past: str
    gerund: str
    noun_verb: str
    again: str
    services: list[ServiceLink]  # url is the template; {q} = search query
    has_fiction: bool  # items are fiction or nonfiction (books)


# ---------- sources ----------


class SourceOut(ORM):
    id: int
    kind: str
    url: str
    site_name: str
    list_title: str
    list_year: int | None
    genre: str | None = None  # what the whole list covers, if it says
    fiction: bool | None = None
    imported_at: datetime
    item_count: int = 0


class ParsedEntry(BaseModel):
    creator: str = Field(min_length=1, max_length=300)
    title: str = Field(min_length=1, max_length=300)
    release_year: int | None = Field(default=None, ge=1900, le=2100)
    rank: int | None = Field(default=None, ge=1)
    genre: str | None = Field(default=None, max_length=100)
    fiction: bool | None = None  # books only; None = unknown


class ParseRequest(BaseModel):
    url: HttpUrl
    kind: Kind = DEFAULT_KIND  # what the list is of; tunes the parser ("Title by Author" …)
    # Optional raw HTML or plain text, for pages that block scrapers or render with JavaScript.
    # When given, the URL is only used as the list's identity and is not fetched.
    content: str | None = None


class ParsePreview(BaseModel):
    url: str
    kind: str
    site_name: str
    list_title: str
    list_year: int | None
    list_genre: str | None = None  # from the list's title ("Best Mysteries of 2026")
    list_fiction: bool | None = None
    strategy: str
    entries: list[ParsedEntry]
    warnings: list[str] = []


class ImportRequest(BaseModel):
    url: HttpUrl
    kind: Kind = DEFAULT_KIND
    site_name: str | None = None
    list_title: str = Field(min_length=1, max_length=500)
    list_year: int | None = Field(default=None, ge=1900, le=2100)
    # Defaults for entries that don't give their own.
    list_genre: str | None = Field(default=None, max_length=100)
    list_fiction: bool | None = None
    entries: list[ParsedEntry] = Field(min_length=1)


class ImportResult(BaseModel):
    source: SourceOut
    items_created: int
    items_matched: int


# ---------- items ----------


class AppearanceOut(ORM):
    source_id: int
    site_name: str
    list_title: str
    url: str
    rank: int | None


class LogEntryOut(ORM):
    """One listen / read: Letterboxd-style diary entry."""

    id: int
    item_id: int
    consumed_on: date | None
    rating: Rating | None
    review: str
    created_at: datetime
    updated_at: datetime


class MediaItemOut(ORM):
    id: int
    kind: str
    creator: str
    title: str
    release_year: int | None
    genre: str | None
    fiction: bool | None  # books only
    appearances: list[AppearanceOut]
    # Your current take: the most recent entry's rating (repeats replace it).
    rating: Rating | None = None
    log_count: int = 0
    last_consumed_on: date | None = None
    entries: list[LogEntryOut] = []  # newest first
    links: list[ServiceLink]
    search_text: str  # "Creator – Title", for the copy-to-clipboard fallback


class ItemPage(BaseModel):
    items: list[MediaItemOut]
    total: int


class ItemUpdate(BaseModel):
    creator: str | None = Field(default=None, min_length=1, max_length=300)
    title: str | None = Field(default=None, min_length=1, max_length=300)
    release_year: int | None = Field(default=None, ge=1900, le=2100)
    genre: str | None = Field(default=None, max_length=100)  # "" or null clears it
    fiction: bool | None = None


# ---------- log entries (diary) ----------


class LogEntryCreate(BaseModel):
    item_id: int
    # The pending pick this answers, if any. Left out, a pending pick for the same item is
    # resolved automatically, so logging from the Library also clears the "How was it?" banner.
    pick_id: int | None = None
    consumed_on: date | None = None
    rating: Rating | None = None
    review: str = Field(default="", max_length=20000)


class LogEntryUpdate(BaseModel):
    consumed_on: date | None = None
    rating: Rating | None = None
    review: str | None = Field(default=None, max_length=20000)


class DiaryEntryOut(LogEntryOut):
    item: MediaItemOut


class DiaryPage(BaseModel):
    items: list[DiaryEntryOut]
    total: int


# ---------- picks ----------


class PickCreate(BaseModel):
    item_id: int
    service: str | None = Field(default=None, max_length=50)


class PickOut(ORM):
    id: int
    service: str | None
    opened_at: datetime
    entry_id: int | None
    skipped_at: datetime | None
    item: MediaItemOut


class ServiceLoginIn(BaseModel):
    token: str = Field(min_length=1, max_length=2000)


class ServiceLoginOut(BaseModel):
    service: str
    connected: bool


class DirectLink(BaseModel):
    url: str | None  # None: the service doesn't have this item; use the search link


class Stats(BaseModel):
    kind: str | None  # None = every kind
    items: int
    sources: int
    logged: int  # items with at least one entry
    entries: int
    # Items by current (latest-entry) rating.
    loved: int
    liked: int
    disliked: int
