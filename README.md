# Media Roulette

Import "best albums of the year" lists from the web, pull a random album, open it in your
music service, and give it a thumbs up or down when you come back.

- **backend/** — Python, FastAPI, SQLAlchemy 2, SQLite
- **frontend/** — React + TypeScript (Vite)

## Running it

Commands live in the `Makefile`; run them from the project root (`make` alone lists them).

| command         | does |
|-----------------|------|
| `make install`  | install backend (uv) and frontend (npm) dependencies — run once first |
| `make dev`      | run backend and frontend together; Ctrl+C stops both |
| `make backend`  | run only the API, on http://localhost:8000 |
| `make frontend` | run only the web app, on http://localhost:5173 |
| `make test`     | run the backend tests |

Open http://localhost:5173. The Vite dev server forwards `/api` to the backend on port 8000.
Interactive API docs are at http://localhost:8000/docs.

Settings (environment variables): `ALBUM_DB_URL` (default `sqlite:///backend/albums.db`),
`ALBUM_CORS_ORIGINS`, `ALBUM_FETCH_TIMEOUT`, `ALBUM_FETCH_USER_AGENT`.

## How it works

### Importing lists
`POST /api/sources/preview` fetches a page and runs several generic parsing strategies over it,
keeping whichever finds the most plausible entries (`app/services/parser.py`):

| strategy  | matches pages like |
|-----------|--------------------|
| jsonld    | pages with schema.org `ItemList` data |
| elements  | `<h2>12. Artist – Album</h2>`, `<li>Artist, "Album"</li>`, table rows |
| lines     | the page text, one entry per line (also used for pasted text) |
| stacked   | `1.` / `Artist` / `Album` on consecutive lines (Pitchfork) |

Nothing is saved yet: the UI shows an editable table so you can fix mistakes, then
`POST /api/sources` saves it. For sites that block scrapers (403) or build the list with
JavaScript, copy the list text from your browser and paste it in — the same parser handles it.
A site that needs its own handling can get one with `@site_parser("example.com")`.

If a list covers a single year ("Best Albums of 2025"), entries without a year are given that
year. Decade and all-time lists are left blank.

### Data model (`app/models.py`)
- **Album**: artist, title, release year, and a normalized `match_key`, so "The National – Boxer"
  and "National – Boxer (Deluxe Edition)" from two lists become one album.
- **Source**: one list (URL, site name, list title, list year).
- **AlbumAppearance**: album ↔ source, with its rank on that list. An album can have many.
- **Pick**: one time you went to listen (which service, when), plus the thumbs up/down
  (`1` / `-1`) once you answer, or `skipped_at` if you say you didn't listen.

### The "rate it when you come back" prompt
Clicking "Open in …" or "Copy" records a pending pick (`POST /api/picks`). The frontend
listens for the window regaining focus or the tab becoming visible, then asks
`GET /api/picks/pending` and shows the prompt. The pending pick is stored on the server, so the
prompt still appears after a reload, the next day, or on another device. "Still listening"
hides it until you leave and come back again; picking a new album supersedes an unrated one.

### Music services
`app/services/music_links.py` builds search links for Spotify, Apple Music, YouTube Music,
Tidal, Deezer, Amazon Music and Bandcamp. They need no API keys and, on phones, open the
installed app. "Copy" puts "Artist – Album" on the clipboard for anything else.

## Toward a mobile app
- `frontend/src/api/` (types + client) uses only `fetch`, so a React Native / Expo app can
  reuse it as-is; call `configureApi({ baseUrl })` at startup.
- In React Native, swap the focus/visibility listeners in `useReturnPrompt` for `AppState`
  `change` events, and `localStorage` in `lib/prefs.ts` for AsyncStorage.
- The API has no user accounts yet; everything is single-user. Adding a `User` table and a
  `user_id` on `Pick` (and probably `Source`) is the main change needed before sharing it.
- Database tables are created on startup with `create_all`. Add Alembic before the schema
  changes once there's data you want to keep.
