"""Tests built on the saved list pages in app/seed/.

Each saved page is a parser fixture: its parsed result must match a reviewed snapshot in
tests/snapshots/<name>.json. If a parser change alters the output on purpose, check the diff
and regenerate with:

    UPDATE_SNAPSHOTS=1 uv run pytest tests/test_seed.py
"""

import json
import os
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.bootstrap import bootstrap, load_manifest, parse_seed
from app.models import LogEntry, MediaItem, Source
from app.schemas import ImportRequest, ParsedEntry
from app.services.importer import import_list

SNAPSHOTS = Path(__file__).parent / "snapshots"
SEEDS = load_manifest()


def _as_snapshot(result) -> dict:
    return {
        "url": result.url,
        "site_name": result.site_name,
        "list_title": result.list_title,
        "list_year": result.list_year,
        "list_genre": result.list_genre,
        "list_fiction": result.list_fiction,
        "strategy": result.strategy,
        "warnings": result.warnings,
        "entries": [
            {
                "rank": e.rank,
                "creator": e.creator,
                "title": e.title,
                "release_year": e.release_year,
                "genre": e.genre,
                "fiction": e.fiction,
            }
            for e in result.entries
        ],
    }


@pytest.mark.parametrize("seed", SEEDS, ids=[s.name for s in SEEDS])
def test_saved_page_parses_to_snapshot(seed):
    actual = _as_snapshot(parse_seed(seed))
    snap = SNAPSHOTS / f"{seed.name}.json"

    if os.getenv("UPDATE_SNAPSHOTS") or not snap.exists():
        snap.parent.mkdir(exist_ok=True)
        snap.write_text(json.dumps(actual, indent=2, ensure_ascii=False) + "\n")
        if not os.getenv("UPDATE_SNAPSHOTS"):
            pytest.fail(f"Created {snap.name} — review it, then re-run the tests.")

    assert actual == json.loads(snap.read_text())


def test_pitchfork_2026_highlights():
    """Spot checks written by hand, so a bad snapshot can't silently bless a parser bug."""
    seed = next(s for s in SEEDS if s.name == "pitchfork-best-albums-2026")
    r = parse_seed(seed)
    assert r.site_name == "Pitchfork"
    assert r.list_title == "The 50 Best Albums of 2026"
    assert r.list_year == 2026
    assert [e.rank for e in r.entries] == list(range(1, 51))
    by_rank = {e.rank: e for e in r.entries}
    assert (by_rank[1].creator, by_rank[1].title) == ("Tinashe", "Popstar")
    assert (by_rank[14].creator, by_rank[14].title) == ("@", "Autosmile")  # one-character artist
    assert (by_rank[33].creator, by_rank[33].title) == ("Mandy, Indiana", "URGH")  # comma in name
    assert by_rank[26].creator == "Jeff Parker / ETA IVtet"
    assert all(e.release_year == 2026 for e in r.entries)


def test_nyt_notable_books_2026_highlights():
    """The NYT blocks downloads; this page was saved from a browser. Titles are set in capitals."""
    seed = next(s for s in SEEDS if s.name == "nytimes-notable-books")
    r = parse_seed(seed)
    assert seed.kind == "book"
    assert r.list_title == "100 Notable Books of 2026"
    assert r.list_year == 2026
    assert len(r.entries) == 100  # 50 fiction + 50 nonfiction, no duplicates from the page's other headings
    by_title = {e.title: e.creator for e in r.entries}
    assert by_title["The Disappearers"] == "Marlon James"  # title split across two <strong> tags
    assert by_title["Korean Messiah"] == "Jonathan Cheng"  # not "Kim Il Sung and …" from a subtitle
    assert by_title["Crossing the Wine-Dark Sea"] == "Emily Wilson"
    assert by_title["Regime Change"] == "Maggie Haberman and Jonathan Swan"
    assert all(e.rank is None and e.release_year == 2026 for e in r.entries)


def test_nyt_notable_books_2026_genres():
    """Each NYT entry sits under a genre label, inside a "Fiction" or "Nonfiction" section."""
    r = parse_seed(next(s for s in SEEDS if s.name == "nytimes-notable-books"))
    assert r.strategy == "site parser (nytimes.com)"
    by_title = {e.title: e for e in r.entries}
    assert (by_title["The Disappearers"].genre, by_title["The Disappearers"].fiction) == ("Literary fiction", True)
    assert (by_title["Korean Messiah"].genre, by_title["Korean Messiah"].fiction) == ("History", False)
    assert by_title["Regime Change"].fiction is False
    assert sum(e.fiction is True for e in r.entries) == sum(e.fiction is False for e in r.entries) == 50
    # The page sets some labels in capitals and some not; they're one genre either way.
    assert sum(e.genre == "Literary fiction" for e in r.entries) == 19
    assert r.list_genre is None  # "100 Notable Books" names no genre


def test_bootstrap_loads_saved_lists_and_is_repeatable(db):
    first = bootstrap(db)
    expected = sum(len(parse_seed(s).entries) for s in SEEDS)
    assert sum(created for _, created, _ in first) == expected
    assert db.scalar(select(func.count(Source.id))) == len(SEEDS)
    assert db.scalar(select(func.count(MediaItem.id))) == expected

    # Log one album, then load again: nothing duplicated, the entry kept.
    album = db.scalar(select(MediaItem).limit(1))
    db.add(LogEntry(item_id=album.id, rating="loved", review="Great"))
    db.commit()

    again = bootstrap(db)
    assert sum(created for _, created, _ in again) == 0
    assert db.scalar(select(func.count(MediaItem.id))) == expected
    assert db.scalar(select(func.count(LogEntry.id)).where(LogEntry.rating == "loved")) == 1


def test_bootstrap_needs_no_network(db, monkeypatch):
    def _no_network(*_args, **_kwargs):
        raise AssertionError("bootstrap tried to use the network")

    monkeypatch.setattr("app.services.parser.fetch_html", _no_network)
    monkeypatch.setattr("httpx.get", _no_network)
    assert bootstrap(db)


def test_bootstrap_keeps_same_titled_albums_apart(db):
    """The real case behind year-aware matching: Pitchfork 2026 #47 shares a title with a 2024 album."""
    import_list(
        db,
        ImportRequest(
            url="https://pitchfork.com/features/lists-and-guides/best-albums-2024/",
            list_title="The 50 Best Albums of 2024",
            list_year=2024,
            entries=[ParsedEntry(creator="Chanel Beads", title="Your Day Will Come", rank=46, release_year=2024)],
        ),
    )
    bootstrap(db)
    beads = db.scalars(select(MediaItem).where(MediaItem.creator == "Chanel Beads").order_by(MediaItem.release_year)).all()
    assert [(a.release_year, [x.rank for x in a.appearances]) for a in beads] == [(2024, [46]), (2026, [47])]
