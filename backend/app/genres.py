"""Genres, and telling fiction from nonfiction.

An item's genre comes from, in order of preference:

  1. the page itself, when it labels each entry (the NYT notable-books list does);
  2. the list's title, e.g. "Top 10 Crime Fiction Books of 2026" -> Crime fiction;
  3. nobody: plenty of lists say nothing, and the genre stays empty.

Whether a book is fiction comes from the page's sections ("Fiction" / "Nonfiction"), the
list's title, or the genre ("Memoir" -> nonfiction). Only books carry it; see
MediaType.has_fiction in media_types.py.

Genres are free text — sites invent their own ("Heist novel", "Exposé") — tidied by
`normalize_genre` so that "LITERARY FICTION" and "literary fiction" are the same genre.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .normalize import clean_text


@dataclass(frozen=True)
class Genre:
    name: str  # how it's stored and shown: "Crime fiction"
    pattern: re.Pattern[str]  # what it looks like in a list title
    fiction: bool | None = None  # what the genre implies, for books


def _g(name: str, words: str, fiction: bool | None = None) -> Genre:
    return Genre(name, re.compile(rf"\b(?:{words})\b", re.I), fiction)


# Most specific first: "true crime" before "crime", "science fiction" before "fiction".
BOOK_GENRES: tuple[Genre, ...] = (
    _g("True crime", r"true[- ]crime", False),
    _g("Science fiction", r"science[- ]fiction|sci[- ]?fi", True),
    _g("Historical fiction", r"historical (?:fiction|novels?)", True),
    _g("Literary fiction", r"literary (?:fiction|novels?)", True),
    _g("Speculative fiction", r"speculative (?:fiction|novels?)", True),
    _g("Crime fiction", r"crime(?: fiction| novels?| books?)?", True),
    _g("Mystery", r"myster(?:y|ies)", True),
    _g("Thriller", r"thrillers?", True),
    _g("Horror", r"horror", True),
    _g("Fantasy", r"fantasy", True),
    _g("Romance", r"romance|romantasy", True),
    _g("Short stories", r"short stor(?:y|ies)|story collections?", True),
    _g("Graphic novel", r"graphic novels?|comics", True),
    _g("Young adult", r"young[- ]adult|(?-i:YA)", None),
    _g("Children's", r"children'?s|kids'?|picture books?", None),
    _g("Poetry", r"poetry|poems", None),
    _g("Memoir", r"memoirs?", False),
    _g("Biography", r"biograph(?:y|ies)", False),
    _g("History", r"(?<!in )history|histories", False),  # not "best books in history"
    _g("Science", r"science", False),
    _g("Essays", r"essays?", False),
    _g("Cookbook", r"cookbooks?|cooking", False),
    _g("Business", r"business", False),
    _g("Politics", r"politics|political", False),
)

ALBUM_GENRES: tuple[Genre, ...] = (
    _g("Hip-hop", r"hip[- ]?hop|rap"),
    _g("R&B", r"r&b|r ?and ?b|rnb"),
    _g("Electronic", r"electronic|dance|edm|techno|house"),
    _g("Metal", r"metal"),
    _g("Punk", r"punk"),
    _g("Rock", r"rock|indie rock"),
    _g("Pop", r"pop"),
    _g("Jazz", r"jazz"),
    _g("Country", r"country"),
    _g("Folk", r"folk|americana"),
    _g("Classical", r"classical"),
    _g("Experimental", r"experimental|ambient"),
    _g("Latin", r"latin|reggaeton|música"),
    _g("Soul", r"soul|funk"),
    _g("Reggae", r"reggae|dancehall"),
)

GENRES_BY_KIND: dict[str, tuple[Genre, ...]] = {"book": BOOK_GENRES, "album": ALBUM_GENRES}

_NONFICTION = re.compile(r"\bnon[- ]?fiction\b", re.I)
_FICTION = re.compile(r"\b(?:fiction|novels?)\b", re.I)


def normalize_genre(s: str | None) -> str | None:
    """'LITERARY FICTION' / 'literary fiction' -> 'Literary fiction'; blank -> None."""
    s = clean_text(s or "").strip(" .")
    if not s:
        return None
    s = s.lower()
    return (s[0].upper() + s[1:])[:100]


def genre_from_title(title: str, kind: str) -> str | None:
    """The genre a whole list covers, from its title, if it names one."""
    for g in GENRES_BY_KIND.get(kind, ()):
        if g.pattern.search(title):
            return g.name
    return None


def fiction_from_text(text: str) -> bool | None:
    """True for "Fiction" / "Best novels", False for "Nonfiction", None if it doesn't say."""
    if _NONFICTION.search(text):
        return False
    if _FICTION.search(text):
        return True
    return None


def fiction_for_genre(genre: str | None) -> bool | None:
    """What a book genre implies: 'Literary fiction' -> True, 'Memoir' -> False."""
    if not genre:
        return None
    for g in BOOK_GENRES:
        if g.name.lower() == genre.lower():
            return g.fiction
    return fiction_from_text(genre)  # "Heist novel" -> True; unknown genres -> None


def resolve(
    has_fiction: bool,
    genre: str | None,
    fiction: bool | None,
    list_genre: str | None = None,
    list_fiction: bool | None = None,
) -> tuple[str | None, bool | None]:
    """An entry's final (genre, fiction): its own values first, then the list's.

    Fiction falls back from the entry's own flag, to what its genre implies, to the list's
    flag, to what the list's genre implies. Kinds without a fiction split always get None.
    """
    genre = normalize_genre(genre) or normalize_genre(list_genre)
    if not has_fiction:
        return genre, None
    for candidate in (fiction, fiction_for_genre(genre), list_fiction, fiction_for_genre(list_genre)):
        if candidate is not None:
            return genre, candidate
    return genre, None
