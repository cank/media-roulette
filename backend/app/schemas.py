"""Pydantic request/response models (the API contract the web and future mobile apps share)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- sources ----------


class SourceOut(ORM):
    id: int
    url: str
    site_name: str
    list_title: str
    list_year: int | None
    imported_at: datetime
    album_count: int = 0


class ParsedEntry(BaseModel):
    artist: str = Field(min_length=1, max_length=300)
    title: str = Field(min_length=1, max_length=300)
    release_year: int | None = Field(default=None, ge=1900, le=2100)
    rank: int | None = Field(default=None, ge=1)


class ParseRequest(BaseModel):
    url: HttpUrl
    # Optional raw HTML or plain text, for pages that block scrapers or render with JavaScript.
    # When given, the URL is only used as the list's identity and is not fetched.
    content: str | None = None


class ParsePreview(BaseModel):
    url: str
    site_name: str
    list_title: str
    list_year: int | None
    strategy: str
    entries: list[ParsedEntry]
    warnings: list[str] = []


class ImportRequest(BaseModel):
    url: HttpUrl
    site_name: str | None = None
    list_title: str = Field(min_length=1, max_length=500)
    list_year: int | None = Field(default=None, ge=1900, le=2100)
    entries: list[ParsedEntry] = Field(min_length=1)


class ImportResult(BaseModel):
    source: SourceOut
    albums_created: int
    albums_matched: int


# ---------- albums ----------


class AppearanceOut(ORM):
    source_id: int
    site_name: str
    list_title: str
    url: str
    rank: int | None


class ServiceLink(BaseModel):
    id: str
    name: str
    url: str


class AlbumOut(ORM):
    id: int
    artist: str
    title: str
    release_year: int | None
    appearances: list[AppearanceOut]
    thumbs_up: int
    thumbs_down: int
    last_rating: Literal[1, -1] | None
    links: list[ServiceLink]
    search_text: str  # "Artist – Title", for the copy-to-clipboard fallback


class AlbumPage(BaseModel):
    items: list[AlbumOut]
    total: int


# ---------- picks / ratings ----------


class PickCreate(BaseModel):
    album_id: int
    service: str | None = Field(default=None, max_length=50)


class PickOut(ORM):
    id: int
    service: str | None
    opened_at: datetime
    rating: int | None
    rated_at: datetime | None
    skipped_at: datetime | None
    album: AlbumOut


class RatingIn(BaseModel):
    rating: Literal["up", "down"]


class Stats(BaseModel):
    albums: int
    sources: int
    rated: int
    thumbs_up: int
    thumbs_down: int


class AlbumUpdate(BaseModel):
    artist: str | None = Field(default=None, min_length=1, max_length=300)
    title: str | None = Field(default=None, min_length=1, max_length=300)
    release_year: int | None = Field(default=None, ge=1900, le=2100)
