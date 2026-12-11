"""Turn a "best albums / books of the year" web page into (rank, creator, title, year) entries.

Every publication lays its lists out differently, so instead of one scraper per site we run
several generic strategies over the page and keep whichever finds the most plausible entries:

  jsonld   schema.org ItemList (MusicAlbum, Book, …) data embedded in the page
  elements one entry per heading / list item / paragraph, e.g. "12. Artist – Album"
  lines    the page's visible text split into lines (also used for pasted plain text)
  stacked  a bare rank on its own line, then creator, then title on the next two lines

The `kind` of list (album, book, …) tunes the line parser: book lists are usually written
"Title by Author", which for music is only trusted next to a rank.

Site-specific parsers can be added with @site_parser("example.com") when a site needs one;
they run first and win if they return anything. They can also pick up what the generic
strategies can't, such as the genre label the NYT prints above each book.

The result is a *preview*: the API returns it to the UI so the user can fix mistakes before
anything is saved.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from .. import config
from ..genres import fiction_from_text, genre_from_title, normalize_genre
from ..media_types import DEFAULT_KIND, media_type
from ..normalize import clean_text, is_shouting, match_key, unshout

# ---------------------------------------------------------------- data types


@dataclass
class Entry:
    creator: str  # artist, author, …
    title: str
    rank: int | None = None
    release_year: int | None = None
    genre: str | None = None  # when the page labels the entry ("Literary fiction")
    fiction: bool | None = None  # when the page says (a "Fiction" / "Nonfiction" section)


@dataclass
class ParseResult:
    url: str
    kind: str
    site_name: str
    list_title: str
    list_year: int | None
    strategy: str
    entries: list[Entry]
    list_genre: str | None = None  # from the title: "Best Mysteries of 2026" -> Mystery
    list_fiction: bool | None = None
    warnings: list[str] = field(default_factory=list)


class FetchError(Exception):
    pass


# ---------------------------------------------------------------- fetching


def fetch_html(url: str) -> str:
    try:
        resp = httpx.get(
            url,
            headers={"User-Agent": config.FETCH_USER_AGENT, "Accept": "text/html,*/*"},
            timeout=config.FETCH_TIMEOUT_SECONDS,
            follow_redirects=True,
        )
    except httpx.HTTPError as e:
        raise FetchError(f"Could not reach {url}: {e}") from e
    if resp.status_code >= 400:
        raise FetchError(
            f"{url} answered HTTP {resp.status_code}. If the site blocks automated requests, "
            "open it in your browser and paste the page text instead."
        )
    return resp.text


# ---------------------------------------------------------------- single-line parsing

_RANK = re.compile(
    r"^\s*(?:(?:#|no\.)\s*(\d{1,3})\s*[.):\-–—]?|(\d{1,3})\s*(?:[.):]|\s[-–—]|[-–—]))\s*", re.I
)
_TRAIL_PAREN = re.compile(r"\s*[\(\[]([^\)\]]*)[\)\]]\s*$")
_SPACE_RUNS = re.compile(r"\s+")
_YEAR = re.compile(r"\b(19[5-9]\d|20\d\d)\b")
_Q_OPEN = "\"'“‘«"
_Q_CLOSE = "\"'”’»"

# Each pattern returns named groups creator/title. Order matters: most specific first.
# The flag says the pattern is only trusted when the line also carried a rank.
_BY = re.compile(r"^(?P<title>.+?),?\s+by\s+(?P<creator>.+)$", re.I)
_COLON = re.compile(r"^(?P<creator>[^:]+?):\s+(?P<title>.+)$")
_SPLITS: list[tuple[re.Pattern[str], bool]] = [
    # Artist, "Album"     (Rolling Stone, Billboard)
    (re.compile(rf"^(?P<creator>.+?),\s*[{_Q_OPEN}](?P<title>.+?)[{_Q_CLOSE}]$"), False),
    # "Album" by Artist   /  "Album" – Artist
    (re.compile(rf"^[{_Q_OPEN}](?P<title>.+?)[{_Q_CLOSE}],?\s*(?:by|[-–—])\s+(?P<creator>.+)$", re.I), False),
    # Artist – Album      (en/em dash)
    (re.compile(r"^(?P<creator>.+?)\s*[–—]\s*(?P<title>.+)$"), False),
    # Artist - Album      (spaced hyphen, so "Jay-Z" survives)
    (re.compile(r"^(?P<creator>.+?)\s+-\s+(?P<title>.+)$"), False),
    # Artist: Album       (Pitchfork)
    (_COLON, False),
    # Album by Artist     -- only trusted when the line also had a rank
    (_BY, True),
    # Artist, Album       -- only trusted when the line also had a rank
    (re.compile(r"^(?P<creator>[^,]+?),\s+(?P<title>.+)$"), True),
]
# Books are written "Title by Author" far more often than "Author – Title", so for them the
# "by" split is tried first and trusted on its own. ("Title, by Author" is the NYT house style.)
# A colon usually starts a subtitle ("Title: A History of …"), so "Author: Title" needs a rank.
_BOOK_SPLITS: list[tuple[re.Pattern[str], bool]] = [(_BY, False)] + [
    (p, needs_rank or p is _COLON) for p, needs_rank in _SPLITS if p is not _BY
]
_SPLITS_BY_KIND = {"album": _SPLITS, "book": _BOOK_SPLITS}

_JUNK = re.compile(
    r"(cookie|subscribe|newsletter|sign up|log in|privacy|advertis|read more|click here|"
    r"listen on|stream it|share this|copyright|©|https?://)",
    re.I,
)


def parse_line(text: str, kind: str = DEFAULT_KIND) -> Entry | None:
    """Parse one line such as '12. Artist – Album (2025)'. Returns None if it doesn't look like one."""
    text = _SPACE_RUNS.sub(" ", unicodedata.normalize("NFKC", text)).strip()
    if not text or len(text) > 220 or _JUNK.search(text):
        return None

    rank = None
    m = _RANK.match(text)
    if m:
        rank = int(m.group(1) or m.group(2))
        text = text[m.end():].strip()

    year = None
    m = _TRAIL_PAREN.search(text)
    if m:
        ym = _YEAR.search(m.group(1))
        if ym:
            year = int(ym.group(1))
            text = text[: m.start()].strip()

    for pattern, needs_rank in _SPLITS_BY_KIND.get(kind, _SPLITS):
        if needs_rank and rank is None:
            continue
        m = pattern.match(text)
        if not m:
            continue
        creator, title = clean_text(m.group("creator")), clean_text(m.group("title"))
        if _plausible(creator) and _plausible(title):
            return Entry(creator=creator, title=title, rank=rank, release_year=year)
    return None


def _plausible(s: str) -> bool:
    """Short enough to be a name, and not a sentence ("Milan W." and "Brat!" are fine)."""
    words = len(s.split())
    if not 0 < len(s) <= 150 or words > 14:
        return False
    return not (words > 6 and s.endswith((".", "?", "!")))


# ---------------------------------------------------------------- strategies

SiteParser = Callable[[BeautifulSoup, str], list[Entry]]
_SITE_PARSERS: dict[str, SiteParser] = {}


def site_parser(domain: str):
    """Register a parser for one site: @site_parser("example.com")."""

    def deco(fn: SiteParser) -> SiteParser:
        _SITE_PARSERS[domain.lower().removeprefix("www.")] = fn
        return fn

    return deco


def _strategy_jsonld(soup: BeautifulSoup, kind: str) -> list[Entry]:
    out: list[Entry] = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        for node in _walk_json(data):
            if not isinstance(node, dict):
                continue
            types = node.get("@type")
            types = types if isinstance(types, list) else [types]
            if "ItemList" not in types:
                continue
            for el in node.get("itemListElement") or []:
                entry = _jsonld_item(el, kind)
                if entry:
                    out.append(entry)
    return out


def _walk_json(data):
    stack = [data]
    while stack:
        cur = stack.pop()
        yield cur
        if isinstance(cur, dict):
            stack.extend(cur.values())
        elif isinstance(cur, list):
            stack.extend(cur)


def _jsonld_item(el, kind: str) -> Entry | None:
    if not isinstance(el, dict):
        return None
    rank = el.get("position")
    item = el.get("item") if isinstance(el.get("item"), dict) else el
    name = item.get("name")
    if not isinstance(name, str):
        return None
    # MusicAlbum has byArtist; Book has author; Movie/TVSeries have director / creator.
    creator = next((item[k] for k in ("byArtist", "author", "director", "creator") if item.get(k)), None)
    if isinstance(creator, list):
        creator = creator[0] if creator else None
    if isinstance(creator, dict):
        creator = creator.get("name")
    year = None
    if isinstance(item.get("datePublished"), str):
        ym = _YEAR.search(item["datePublished"])
        year = int(ym.group(1)) if ym else None
    try:
        rank = int(rank) if rank is not None else None
    except (TypeError, ValueError):
        rank = None

    if isinstance(creator, str) and creator.strip():
        return Entry(creator=clean_text(creator), title=clean_text(name), rank=rank, release_year=year)
    parsed = parse_line(name, kind)  # name may be "Artist – Album"
    if parsed:
        parsed.rank = parsed.rank or rank
        parsed.release_year = parsed.release_year or year
    return parsed


_ELEMENT_GROUPS = {
    "headings": ["h2", "h3", "h4", "h5"],
    "list items": ["li"],
    "paragraphs": ["p", "strong", "b"],
    "table rows": ["tr"],
}


def _strategy_elements(soup: BeautifulSoup, kind: str) -> tuple[str, list[Entry]]:
    best: tuple[str, list[Entry]] = ("elements", [])
    for label, tags in _ELEMENT_GROUPS.items():
        entries = []
        for el in soup.find_all(tags):
            if el.name == "tr":
                cells = [clean_text(c.get_text(" ")) for c in el.find_all(["td", "th"])]
                text = _row_to_line(cells)
            else:
                text = _element_text(el)
            e = parse_line(text, kind) if text else None
            if e:
                entries.append(e)
        if _score(entries) > _score(best[1]):
            best = (f"elements ({label})", entries)
    return best


_BREAKS = {"br", "p", "div", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "td", "th", "tr", "blockquote", "section", "article"}


def _element_text(el) -> str:
    """Text of an element, with spaces only where the markup breaks a line.

    Inline tags join with no space, so "<strong>THE DISAPPEARER</strong><strong>S</strong>"
    reads "THE DISAPPEARERS" rather than "THE DISAPPEARER S".
    """
    parts: list[str] = []
    for node in el.descendants:
        if isinstance(node, str):
            parts.append(node)
        elif node.name in _BREAKS:
            parts.append(" ")
    return "".join(parts)


@site_parser("nytimes.com")
def _nytimes(soup: BeautifulSoup, kind: str) -> list[Entry]:
    """NYT Book Review lists ("100 Notable Books"): each entry is a "TITLE, by Author" <h3>,
    after a short genre label (<p>Literary fiction</p>), in "Fiction" / "Nonfiction" <h2>
    sections. Other NYT layouts find nothing here and fall back to the generic strategies."""
    entries: list[Entry] = []
    fiction = None
    for el in soup.find_all(["h2", "h3"]):
        text = clean_text(_element_text(el))
        if el.name == "h2":
            fiction = fiction_from_text(text) if len(text.split()) <= 3 else None
            continue
        entry = parse_line(text, kind)
        if entry is None:
            continue
        label = el.find_previous_sibling("p")
        label_text = clean_text(label.get_text(" ")) if label else ""
        if 0 < len(label_text.split()) <= 5 and not label_text.endswith((".", "?", "!")):
            entry.genre = normalize_genre(label_text)
        entry.fiction = fiction
        entries.append(entry)
    return entries if len(entries) >= 5 else []  # a few stray headings aren't the list


def _row_to_line(cells: list[str]) -> str:
    cells = [c for c in cells if c]
    if len(cells) >= 3 and cells[0].rstrip(".").isdigit():
        return f"{cells[0].rstrip('.')}. {cells[1]} – {cells[2]}"
    if len(cells) == 2:
        return f"{cells[0]} – {cells[1]}"
    return ""


def _text_lines(text: str) -> list[str]:
    return [ln for ln in (clean_text(x) for x in text.splitlines()) if ln]


def _strategy_lines(lines: list[str], kind: str) -> list[Entry]:
    return [e for e in (parse_line(ln, kind) for ln in lines) if e]


_BARE_RANK = re.compile(r"^(?:#\s*)?(\d{1,3})\.?$")


def _strategy_stacked(lines: list[str]) -> list[Entry]:
    """'1.' / 'Artist' / 'Album' (or 'Author' / 'Title') on consecutive lines."""
    found: list[tuple[bool, Entry]] = []  # (rank line had a trailing dot, entry)
    i = 0
    while i < len(lines) - 2:
        m = _BARE_RANK.match(lines[i])
        a, t = lines[i + 1], lines[i + 2]
        if (
            m
            and _plausible(a)
            and _plausible(t)
            # A creator can be all digits ("454"), but not another "12." rank marker.
            and not (_BARE_RANK.match(a) and a.endswith("."))
            and not _BARE_RANK.match(t)
            and not _JUNK.search(a + t)
        ):
            found.append((lines[i].endswith("."), Entry(creator=a, title=t, rank=int(m.group(1)))))
            i += 3
        else:
            i += 1
    # Lists number their entries one way; if most ranks read "12.", a bare "454" is something else.
    dotted = sum(1 for d, _ in found if d)
    if found and dotted >= 0.8 * len(found):
        return [e for d, e in found if d]
    return [e for _, e in found]


def _dedupe(entries: list[Entry]) -> list[Entry]:
    seen: dict[tuple[str, int | None], Entry] = {}
    for e in entries:
        k = (match_key(e.creator, e.title), e.release_year)
        if k not in seen:
            seen[k] = e
    return list(seen.values())


def _score(entries: list[Entry]) -> float:
    entries = _dedupe(entries)
    if not entries:
        return 0
    ranked = sum(1 for e in entries if e.rank is not None)
    # Prefer results where most lines carry a rank and the ranks are distinct.
    distinct = len({e.rank for e in entries if e.rank is not None})
    return len(entries) + 0.5 * ranked + 0.5 * distinct


# ---------------------------------------------------------------- page metadata


def _site_name(soup: BeautifulSoup | None, url: str) -> str:
    if soup:
        og = soup.find("meta", property="og:site_name")
        if og and og.get("content"):
            return clean_text(og["content"])
    return (urlparse(url).hostname or url).removeprefix("www.")


def _list_title(soup: BeautifulSoup | None, url: str) -> str:
    if soup:
        for getter in (
            lambda: (soup.find("meta", property="og:title") or {}).get("content"),
            lambda: soup.h1 and soup.h1.get_text(" "),
            lambda: soup.title and soup.title.get_text(" "),
        ):
            val = getter()
            if val and clean_text(val):
                return clean_text(val)[:500]
    path = urlparse(url).path.strip("/").split("/")[-1] if urlparse(url).path.strip("/") else ""
    return path.replace("-", " ").replace("_", " ").strip().title() or url


_DECADE = re.compile(r"\b(19|20)\d0s\b|\bdecade\b|\ball[- ]time\b|\b(19|20)\d\d\s*[-–—]\s*(19|20)?\d\d\b", re.I)


def _list_year(title: str, url: str) -> int | None:
    """The single year a list covers ('Best Albums of 2025'), or None for decade/all-time lists."""
    for text in (title, url):
        if _DECADE.search(text):
            return None
        years = {int(y) for y in _YEAR.findall(text)}
        if len(years) == 1:
            return years.pop()
    return None


# ---------------------------------------------------------------- entry point


def _unshout_house_style(entries: list[Entry]) -> None:
    """If a page sets (nearly) all its titles in capitals, that's house style: title-case them.

    A lone "GNX" on a normally cased list is left alone, since there it's the real title.
    """
    for attr in ("title", "creator"):
        if entries and sum(is_shouting(getattr(e, attr)) for e in entries) >= 0.8 * len(entries):
            for e in entries:
                setattr(e, attr, unshout(getattr(e, attr)))


def looks_like_html(content: str) -> bool:
    return bool(re.search(r"<\s*(html|body|div|p|li|h[1-6]|article|table)\b", content, re.I))


def parse_page(url: str, content: str | None = None, kind: str = DEFAULT_KIND) -> ParseResult:
    """Parse `content` (HTML or plain text) or, if not given, fetch `url` and parse that."""
    mt = media_type(kind)
    if content is None:
        content = fetch_html(url)

    soup = None
    if looks_like_html(content):
        soup = BeautifulSoup(content, "html.parser")
        jsonld = _strategy_jsonld(soup, kind)  # read scripts before we strip them
        for t in soup(["script", "style", "noscript", "nav", "footer", "header", "aside", "form"]):
            t.decompose()
        lines = _text_lines(soup.get_text("\n"))
    else:
        jsonld = []
        lines = _text_lines(content)

    candidates: list[tuple[str, list[Entry]]] = []
    host = (urlparse(url).hostname or "").removeprefix("www.")
    if soup and host in _SITE_PARSERS:
        site_entries = _SITE_PARSERS[host](soup, kind)
        if site_entries:
            candidates.append((f"site parser ({host})", site_entries))
    if not candidates:
        candidates.append(("jsonld", jsonld))
        if soup:
            candidates.append(_strategy_elements(soup, kind))
        candidates.append(("lines", _strategy_lines(lines, kind)))
        candidates.append(("stacked", _strategy_stacked(lines)))

    strategy, entries = max(candidates, key=lambda c: _score(c[1]))
    entries = _dedupe(entries)
    _unshout_house_style(entries)

    list_title = _list_title(soup, url)
    list_year = _list_year(list_title, url)
    list_genre = genre_from_title(list_title, kind)
    list_fiction = fiction_from_text(list_title) if mt.has_fiction else None
    warnings: list[str] = []

    if not entries:
        warnings.append(
            f"No {mt.noun_plural} found. The page may load its list with JavaScript or block automated "
            "requests — try copying the list text from your browser and pasting it in."
        )
    else:
        if list_year:
            # A "best of 2025" list implies 2025 releases unless the entry said otherwise.
            for e in entries:
                e.release_year = e.release_year or list_year
        ranks = [e.rank for e in entries if e.rank is not None]
        if not ranks:
            warnings.append(f"No rankings found; {mt.noun_plural} will be stored unranked.")
        elif len(ranks) != len(set(ranks)):
            warnings.append("Some rankings repeat — please check them.")
        if len(entries) < 5:
            warnings.append(f"Only {len(entries)} {mt.noun_plural} found; the list may be incomplete.")
        if ranks and len(ranks) == len(entries):
            entries.sort(key=lambda e: e.rank or 0)

    return ParseResult(
        url=url,
        kind=kind,
        site_name=_site_name(soup, url),
        list_title=list_title,
        list_year=list_year,
        strategy=strategy,
        entries=entries,
        warnings=warnings,
        list_genre=list_genre,
        list_fiction=list_fiction,
    )
