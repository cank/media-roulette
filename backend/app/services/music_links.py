"""Links that open an album in each streaming service.

These are search URLs, which need no API keys and work for every album. On phones, the
https links for Spotify, Apple Music, YouTube Music, etc. are universal links that open the
installed app. Swapping in exact album URLs later (via each service's API) only touches this file.
"""

from urllib.parse import quote, quote_plus

SERVICES: list[tuple[str, str, str]] = [
    # id, display name, URL template ({q} = URL-encoded "artist album")
    ("spotify", "Spotify", "https://open.spotify.com/search/{q_path}/albums"),
    ("apple", "Apple Music", "https://music.apple.com/us/search?term={q}"),
    ("youtube", "YouTube Music", "https://music.youtube.com/search?q={q}"),
    ("tidal", "Tidal", "https://listen.tidal.com/search/albums?q={q}"),
    ("deezer", "Deezer", "https://www.deezer.com/search/{q_path}/album"),
    ("amazon", "Amazon Music", "https://music.amazon.com/search/{q_path}?filter=IsLibrary%7Cfalse&sc=none"),
    ("bandcamp", "Bandcamp", "https://bandcamp.com/search?q={q}&item_type=a"),
]

SERVICE_IDS = {s[0] for s in SERVICES}


def search_text(artist: str, title: str) -> str:
    return f"{artist} – {title}"


def links_for(artist: str, title: str) -> list[dict]:
    query = f"{artist} {title}"
    q, q_path = quote_plus(query), quote(query, safe="")
    return [
        {"id": sid, "name": name, "url": tpl.format(q=q, q_path=q_path)}
        for sid, name, tpl in SERVICES
    ]
