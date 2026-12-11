# Media Roulette

Import "best of the year" lists from the web — albums today, books too, movies and TV next —
pull a random one, open it in your music service / bookshop, and log it Letterboxd-style when
you're done: the date, whether you loved / liked / disliked it, and a review.

The header's context switcher (Music / Books) picks which kind of media you're looking at;
Discover, Library, Diary and Import all work within that kind.

- **backend/** — Python, FastAPI, SQLAlchemy 2, SQLite
- **frontend/** — React + TypeScript (Vite)

## Running it

Commands live in the `Makefile`; run them from the project root (`make` alone lists them).

| command         | does |
|-----------------|------|
| `make install`  | install backend (uv) and frontend (npm) dependencies — run once first |
| `make bootstrap`| preload the saved lists into the database; no internet needed |
| `make dev`      | run backend and frontend together; Ctrl+C stops both |
| `make backend`  | run only the API, on http://localhost:8000 |
| `make frontend` | run only the web app, on http://localhost:5173 |
| `make test`     | run the backend tests |
| `make seed-add URL=… [KIND=book] [FILE=page.html]` | download a list page (or use one saved from your browser) and add it to the saved set |
| `make migrate`  | apply pending database migrations (the app also does this on startup) |
| `make migration MSG="…"` | generate a migration from model changes |

A fresh setup is `make install && make bootstrap && make dev`.

Open http://localhost:5173. The Vite dev server forwards `/api` to the backend on port 8000.
Interactive API docs are at http://localhost:8000/docs.

Settings (environment variables): `ALBUM_DB_URL` (default `sqlite:///backend/albums.db`),
`ALBUM_CORS_ORIGINS`, `ALBUM_FETCH_TIMEOUT`, `ALBUM_FETCH_USER_AGENT`.

## How it works

### Bootstrap mode (preloaded lists)
`backend/app/seed/` holds saved copies of real list pages (gzipped HTML, exactly as downloaded or saved)
and a `manifest.json` naming each page's original URL. `make bootstrap` runs every saved page
through the normal parser and imports it — no network access. It's safe to run again: lists
already in the database are updated in place and your diary is kept.

Currently saved:
- Pitchfork, *The 50 Best Albums of 2026* (saved 2026-12-09)
- The New York Times, *100 Notable Books of 2026* (saved 2026-12-11, from a browser: the NYT
  blocks downloads). Each book carries the page's genre label and its Fiction / Nonfiction section.

The same files are the parser's test fixtures. `tests/test_seed.py` parses each one and
compares the result with a reviewed snapshot in `tests/snapshots/<name>.json`, so any parser
change that alters a real list's output fails the tests.

To add a list: `make seed-add URL=https://…` (`KIND=book` for a book list), then `make test`.
If the site blocks downloads, save the page in your browser (File → Save Page As…) and pass it
with `FILE=~/Downloads/page.html`; the URL is still recorded as the list's address. The first run writes the new
snapshot and fails on purpose so you look at it; check the entries, then run the tests again.
If you change the parser on purpose, regenerate snapshots with
`cd backend && UPDATE_SNAPSHOTS=1 uv run pytest tests/test_seed.py` and review the git diff.

### Importing lists
`POST /api/sources/preview` fetches a page and runs several generic parsing strategies over it,
keeping whichever finds the most plausible entries (`app/services/parser.py`):

| strategy  | matches pages like |
|-----------|--------------------|
| jsonld    | pages with schema.org `ItemList` data (`MusicAlbum.byArtist`, `Book.author`, …) |
| elements  | `<h2>12. Artist – Album</h2>`, `<li>Artist, "Album"</li>`, table rows |
| lines     | the page text, one entry per line (also used for pasted text) |
| stacked   | `1.` / `Artist` / `Album` on consecutive lines (Pitchfork) |

The request says what kind of list it is (`kind`), which tunes the line parser: book lists are
usually "Title by Author" / "Title, by Author", which for music is only trusted next to a rank.

Nothing is saved yet: the UI shows an editable table so you can fix mistakes, then
`POST /api/sources` saves it. For sites that block scrapers (403) or build the list with
JavaScript, copy the list text from your browser and paste it in — the same parser handles it.
A site that needs its own handling can get one with `@site_parser("example.com")`.

If a list covers a single year ("Best Albums of 2025"), entries without a year are given that
year. Decade and all-time lists are left blank.

### Media types (`app/media_types.py`)
Every kind of media shares one table and one set of screens; what differs is described in a
small registry: the words the UI uses (`noun` "album"/"book", `creator_label` "Artist"/"Author",
`verb` "listen"/"read", `again` "Relisten"/"Reread", …) and the services an item can be opened
in (Spotify, Apple Music, Qobuz, … / Goodreads, StoryGraph, Open Library, Bookshop.org, Kobo, Kindle,
Audible, Libby). `GET /api/media-types` hands this to the UI, which builds the context switcher
and all its labels from it. Adding movies or TV means adding a `MediaType` here and a one-line
subclass in `models.py` — no schema change, no new screens.

### Data model (`app/models.py`)
- **MediaItem**: the base for everything that can be on a list — `kind` ("album", "book"),
  `creator` (artist, author, …), `title`, `release_year`, and a normalized `match_key`, so
  "The National – Boxer" and "National – Boxer (Deluxe Edition)" from two lists become one
  item. `Album` and `Book` are single-table-inheritance subclasses (same table, told apart by
  `kind`), ready for kind-specific columns later. The release year is also part of an item's
  identity, because creators reuse titles (Chanel Beads have two albums called *Your Day Will
  Come*, 2024 and 2026): same name with different known years means different items, while an
  entry with no year joins the existing item (`app/services/matching.py`). Kinds never merge: a
  book and an album with the same creator and title are different items. Re-importing a list
  replaces its entries.
- **Source**: one list (URL, site name, list title, list year) — of one kind.
- **Appearance**: item ↔ source, with its rank on that list. An item can have many.
- **LogEntry**: one listen / read, like a Letterboxd diary entry — `consumed_on` (a date,
  optional), `rating` (`loved`, `liked`, `disliked`, or none), `review` (free text). An item can
  have many (relistens, rereads). Everything but the item is optional, so logging with nothing
  filled in still records that you listened / read.
- **Pick**: one time you went off to listen / read (which service, when). It is "pending" until
  it is answered by a log entry (`entry_id`) or dismissed (`skipped_at`).

An item's "current take" (`rating` on `MediaItemOut`) is its most recent entry's, so logging a
repeat with a new verdict replaces the old one while the old entry stays in the diary. New
entries are pre-filled with the current take, as Letterboxd does.

### Logging, rating and reviewing
- **From anywhere an item is shown** — the Library rows ("Rate" / "Log"), the Discover card,
  the Diary — the "I listened to… / I read…" dialog opens: date (defaults to today, can be left
  blank), review, and one of ♥ Loved / 👍 Liked / 👎 Disliked (press it again to clear). `POST
  /api/entries`; edit with `PATCH /api/entries/{id}`, remove with `DELETE`.
- **The "How was it?" banner.** Clicking "Open in …" or "Copy" records a pending pick
  (`POST /api/picks`), shown as a small banner at the top of the app (`GET /api/picks/pending`)
  — never a popup. "Log it" opens the log dialog and sends `pick_id` with the entry, which
  resolves the pick; "Dismiss" skips it for good. The pending pick is stored on the server, so
  the banner survives a reload, the next day, or another device. Opening a new item supersedes
  an unanswered one, and logging an item from the Library answers its pick too. The banner
  shows whatever kind the pick was, even if you've since switched context.
- **Diary tab**: every entry of the current kind, newest first, grouped by month, with a ↻ mark
  on relistens / rereads.
- **Library filters**: status (not listened / listened / loved / liked / disliked / listened
  but not rated) and sorting by creator, rating (loved first) or recently listened
  (`GET /api/items?kind=&status=&sort=`). Discover skips items you've logged unless "Include
  … I've already logged" is ticked (`include_logged`).

### Schema migrations (Alembic)
The schema is managed by Alembic; `backend/alembic/versions/` holds the migrations and is the
only way tables get created — there is no `create_all`. (While the data model is still
settling there is a single initial migration, regenerated on change; once a database exists
that you want to keep, add migrations instead.) `init_db()` (app startup, bootstrap,
tests) runs `alembic upgrade head` on whatever database `ALBUM_DB_URL` points at, so a fresh
database and a migrated one always look the same.

Changing a model:
1. Edit `app/models.py`.
2. `make migration MSG="add mood to log entries"` — Alembic compares the models with the
   database and writes `alembic/versions/<date>-<id>_add_mood_to_log_entries.py`.
3. Review it (autogenerate misses renames, data backfills and some constraint changes), then
   `make migrate` or just start the app.
4. `make test`: `tests/test_migrations.py` fails if the models and migrations disagree, and
   checks the migration chain downgrades and re-upgrades cleanly.

`alembic/env.py` takes the URL from the app's settings, renders SQLite changes in batch mode
(SQLite can't `ALTER` most things, so tables are rebuilt), and accepts an existing connection
from the app so startup migrations run inside its transaction. The data model is still
settling, so there is a single initial migration; databases from before it aren't upgraded —
delete `albums.db` and run `make bootstrap`.

### Services
Each media type's services (see above) are search links, which need no API keys and, on
phones, open the installed app. The preferred service is remembered per kind. "Copy" puts
"Creator – Title" on the clipboard for anything else.

- **Libby** needs your library's code (e.g. `lapl`). The app asks the first time you open a
  book in Libby, or set it next to "I read on" in the header. It's kept in your browser.
- **Qobuz** search links need no login, but go to the store's search page. Connect Qobuz
  ("Connect Qobuz" in the header when it's your service) and albums open directly at
  `open.qobuz.com/album/<id>`, which opens the Qobuz app if installed. Qobuz has no public sign-in
  for other apps, so you paste your browser's token: sign in at play.qobuz.com, open the developer
  tools' Network tab, click a request to `www.qobuz.com/api.json`, and copy its
  `X-User-Auth-Token` header. The token is checked with Qobuz, then kept in `backend/qobuz.json`
  (git-ignored, readable by you only). The app id Qobuz also wants is read from its web player
  and fetched again if it changes (`app/services/qobuz.py`). If the token expires, albums fall
  back to the search page and the header offers "Reconnect Qobuz".

## Toward a mobile app
- `frontend/src/api/` (types + client) uses only `fetch`, so a React Native / Expo app can
  reuse it as-is; call `configureApi({ baseUrl })` at startup.
- In React Native, swap the visibility listener in `usePendingPick` for `AppState`
  `change` events, and `localStorage` in `lib/prefs.ts` for AsyncStorage.
- The UI never hard-codes a media kind: every label comes from `/api/media-types`, so a new
  kind on the backend appears in the switcher with the right words automatically.
- The API has no user accounts yet; everything is single-user. Adding a `User` table and a
  `user_id` on `Pick` (and probably `Source`) is the main change needed before sharing it.
- Schema changes already go through Alembic, so a deployed database can be upgraded in place.
