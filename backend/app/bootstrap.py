"""Bootstrap mode: preload the lists saved in app/seed/, with no internet connection needed.

Each list is stored as the original web page (gzipped HTML) and listed in seed/manifest.json.
Loading runs the pages through the same parser the app uses for live imports, so the saved
pages double as parser test fixtures (see tests/test_seed.py).

    uv run python -m app.bootstrap                      # load every saved list into the database
    uv run python -m app.bootstrap add URL [--kind book] # download a page and add it to the seed set
    uv run python -m app.bootstrap add URL --file page.html  # …or use a page saved from your browser

Loading is safe to repeat: a list that's already in the database is updated in place, and
your ratings are kept.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from .media_types import DEFAULT_KIND, KINDS
from .schemas import ImportRequest, ParsedEntry
from .services.importer import import_list
from .services.parser import ParseResult, fetch_html, parse_page

SEED_DIR = Path(__file__).resolve().parent / "seed"
MANIFEST = SEED_DIR / "manifest.json"


@dataclass(frozen=True)
class SeedPage:
    url: str
    file: str  # path relative to SEED_DIR
    saved_at: str
    kind: str = DEFAULT_KIND  # "album", "book", …

    @property
    def path(self) -> Path:
        return SEED_DIR / self.file

    @property
    def name(self) -> str:
        """Short id, e.g. 'pitchfork-best-albums-2026'."""
        return Path(self.file).name.removesuffix(".gz").removesuffix(".html")


def load_manifest() -> list[SeedPage]:
    data = json.loads(MANIFEST.read_text())
    return [SeedPage(**p) for p in data["pages"]]


def read_page(seed: SeedPage) -> str:
    raw = seed.path.read_bytes()
    if seed.path.suffix == ".gz":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8")


def parse_seed(seed: SeedPage) -> ParseResult:
    return parse_page(seed.url, read_page(seed), kind=seed.kind)


def bootstrap(db: Session) -> list[tuple[SeedPage, int, int]]:
    """Load every saved list. Returns (page, albums created, albums already present) per list."""
    results = []
    for seed in load_manifest():
        parsed = parse_seed(seed)
        if not parsed.entries:
            raise ValueError(f"{seed.file}: the parser found no albums")
        source, created, matched = import_list(
            db,
            ImportRequest(
                url=seed.url,
                kind=seed.kind,
                site_name=parsed.site_name,
                list_title=parsed.list_title,
                list_year=parsed.list_year,
                list_genre=parsed.list_genre,
                list_fiction=parsed.list_fiction,
                entries=[
                    ParsedEntry(
                        creator=e.creator,
                        title=e.title,
                        rank=e.rank,
                        release_year=e.release_year,
                        genre=e.genre,
                        fiction=e.fiction,
                    )
                    for e in parsed.entries
                ],
            ),
        )
        results.append((seed, created, matched))
    return results


def _slug(url: str) -> str:
    u = urlparse(url)
    site = (u.hostname or "page").removeprefix("www.").split(".")[0]
    last = [re.sub(r"\.s?html?$", "", p) for p in u.path.split("/") if p][-1:] or ["list"]
    return re.sub(r"[^a-z0-9]+", "-", f"{site}-{last[0]}".lower()).strip("-")


def add_seed(
    url: str, name: str | None = None, kind: str = DEFAULT_KIND, file: Path | None = None
) -> tuple[SeedPage, ParseResult]:
    """Download `url` (or read `file`, for sites that block downloads), save it to seed/pages/,
    and add (or refresh) it in the manifest."""
    html = file.expanduser().read_text(encoding="utf-8") if file else fetch_html(url)
    parsed = parse_page(url, html, kind=kind)
    rel = f"pages/{name or _slug(url)}.html.gz"
    (SEED_DIR / rel).parent.mkdir(parents=True, exist_ok=True)
    # mtime=0 keeps the file byte-identical if the page hasn't changed.
    (SEED_DIR / rel).write_bytes(gzip.compress(html.encode("utf-8"), compresslevel=9, mtime=0))

    seed = SeedPage(url=url, file=rel, saved_at=date.today().isoformat(), kind=kind)
    pages = [p for p in load_manifest() if p.url != url and p.file != rel] + [seed]
    MANIFEST.write_text(json.dumps({"pages": [p.__dict__ for p in pages]}, indent=2) + "\n")
    return seed, parsed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.bootstrap", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("load", help="load every saved list into the database (default)")
    add = sub.add_parser("add", help="download a list page and add it to the saved set")
    add.add_argument("url")
    add.add_argument("--name", help="file name to save as (default: from the URL)")
    add.add_argument("--kind", choices=KINDS, default=DEFAULT_KIND, help="what the list is of (default: album)")
    add.add_argument("--file", type=Path, help="a copy of the page saved from your browser, instead of downloading it")
    args = ap.parse_args(argv)

    if args.cmd == "add":
        seed, parsed = add_seed(args.url, args.name, args.kind, args.file)
        print(f"Saved {seed.file}: {len(parsed.entries)} {seed.kind}s found ({parsed.strategy}).")
        for w in parsed.warnings:
            print(f"  warning: {w}")
        print("Next: run `make test` (it will ask you to create a snapshot), then `make bootstrap`.")
        return 0 if parsed.entries else 1

    from .database import SessionLocal, init_db

    init_db()
    with SessionLocal() as db:
        for seed, created, matched in bootstrap(db):
            print(f"{seed.name}: {created} new {seed.kind}s, {matched} already in the library")
    return 0


if __name__ == "__main__":
    sys.exit(main())
