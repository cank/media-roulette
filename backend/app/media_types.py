"""The kinds of media the app handles (music, books, …) and what differs between them.

Everything kind-specific that isn't a database column lives here: the words the UI uses
("album" / "book", "Artist" / "Author", "listen" / "read") and the services an item can be
opened in. To add a kind (say, movies): add a MediaType below and a polymorphic subclass in
models.py. No schema change is needed — every kind shares the media_items table.

Service links are search URLs, which need no API keys and work for every item. On phones the
https links open the installed app where one exists. Swapping in exact item URLs later (via a
service's API) only touches this file.
"""

from dataclasses import dataclass
from urllib.parse import quote, quote_plus


@dataclass(frozen=True)
class ServiceSetting:
    """Something a service's links need from the user, e.g. which library they use Libby with.

    The value lives with the user's other per-device preferences, not on the server: links are
    sent with a `{key}` placeholder that the app fills in.
    """

    key: str  # placeholder name in the url template: "library"
    label: str  # "Libby library"
    help: str  # how to find the value
    example: str  # a sample value, shown as a placeholder


@dataclass(frozen=True)
class Service:
    id: str
    name: str
    url: str  # template: {q} = URL-encoded "creator title", {q_path} = path-safe variant
    setting: ServiceSetting | None = None
    # Set when signing in lets the app open items directly instead of searching (Qobuz):
    # how to get the login token. See routers/services.py.
    login_help: str | None = None


@dataclass(frozen=True)
class MediaType:
    kind: str  # stored in media_items.kind and sources.kind
    label: str  # context switcher: "Music"
    noun: str  # "album"
    noun_plural: str  # "albums"
    creator_label: str  # "Artist"
    verb: str  # "listen"   — "Listen" button, "wherever you listen"
    past: str  # "listened" — "Listened on", "I listened to…"
    gerund: str  # "listening" — "Still listening"
    noun_verb: str  # "listen" as a noun: "log a listen", "2 listens"
    again: str  # "Relisten" — a repeat in the diary
    services: tuple[Service, ...]
    has_fiction: bool = False  # items are fiction or nonfiction (books; music has no such split)

    def search_text(self, creator: str, title: str) -> str:
        return f"{creator} – {title}"

    def links_for(self, creator: str, title: str) -> list[dict]:
        query = f"{creator} {title}"
        q, q_path = quote_plus(query), quote(query, safe="")
        links = []
        for s in self.services:
            keep = {s.setting.key: f"{{{s.setting.key}}}"} if s.setting else {}  # left for the app to fill
            links.append(
                {
                    "id": s.id,
                    "name": s.name,
                    "url": s.url.format(q=q, q_path=q_path, **keep),
                    "setting": s.setting,
                    "login": s.login_help is not None,
                }
            )
        return links


MUSIC = MediaType(
    kind="album",
    label="Music",
    noun="album",
    noun_plural="albums",
    creator_label="Artist",
    verb="listen",
    past="listened",
    gerund="listening",
    noun_verb="listen",
    again="Relisten",
    services=(
        Service("spotify", "Spotify", "https://open.spotify.com/search/{q_path}/albums"),
        Service("apple", "Apple Music", "https://music.apple.com/us/search?term={q}"),
        Service("youtube", "YouTube Music", "https://music.youtube.com/search?q={q}"),
        Service("tidal", "Tidal", "https://listen.tidal.com/search/albums?q={q}"),
        # The web player's search needs a signed-in API token; the store's search doesn't, and its
        # album pages open in the Qobuz app.
        Service(
            "qobuz",
            "Qobuz",
            "https://www.qobuz.com/us-en/search/albums/{q_path}",
            login_help="Sign in at play.qobuz.com, open your browser's developer tools (Network tab), click any "
            "request to www.qobuz.com/api.json, and copy its X-User-Auth-Token header.",
        ),
        Service("deezer", "Deezer", "https://www.deezer.com/search/{q_path}/album"),
        Service("amazon", "Amazon Music", "https://music.amazon.com/search/{q_path}?filter=IsLibrary%7Cfalse&sc=none"),
        Service("bandcamp", "Bandcamp", "https://bandcamp.com/search?q={q}&item_type=a"),
    ),
)

BOOKS = MediaType(
    kind="book",
    label="Books",
    noun="book",
    noun_plural="books",
    creator_label="Author",
    verb="read",
    past="read",
    gerund="reading",
    noun_verb="read",
    again="Reread",
    services=(
        Service("goodreads", "Goodreads", "https://www.goodreads.com/search?q={q}"),
        Service("storygraph", "The StoryGraph", "https://app.thestorygraph.com/browse?search_term={q}"),
        Service("openlibrary", "Open Library", "https://openlibrary.org/search?q={q}"),
        Service("bookshop", "Bookshop.org", "https://bookshop.org/search?keywords={q}"),
        Service("kobo", "Kobo", "https://www.kobo.com/us/en/search?query={q}"),
        Service("kindle", "Amazon / Kindle", "https://www.amazon.com/s?k={q}&i=stripbooks"),
        Service("audible", "Audible", "https://www.audible.com/search?keywords={q}"),
        Service(
            "libby",
            "Libby",
            # {library} is the library's Libby code ("lapl"); without one Libby asks which library.
            "https://libbyapp.com/search/{library}/search/query-{q_path}/page-1",
            ServiceSetting(
                key="library",
                label="Libby library",
                help="Your library's code in Libby: open your library in Libby and copy the word after "
                "libbyapp.com/library/ in the address (e.g. lapl). Pasting the whole address works too.",
                example="lapl",
            ),
        ),
    ),
    has_fiction=True,
)

MEDIA_TYPES: dict[str, MediaType] = {m.kind: m for m in (MUSIC, BOOKS)}
KINDS = tuple(MEDIA_TYPES)
DEFAULT_KIND = MUSIC.kind


def media_type(kind: str) -> MediaType:
    try:
        return MEDIA_TYPES[kind]
    except KeyError:
        raise ValueError(f"unknown media kind {kind!r}; expected one of {', '.join(KINDS)}") from None
