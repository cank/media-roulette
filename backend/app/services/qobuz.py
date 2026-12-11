"""Open an item straight in Qobuz, using your own Qobuz login.

Qobuz has no public search link that works without signing in (its web player searches through
its API), so with no login the app links to the store's search page. Once you connect Qobuz,
"Open in Qobuz" looks the album up and opens it directly:

    https://open.qobuz.com/album/<id>   (opens the Qobuz app if it's installed, else the web player)

How the login works (the same approach as other Qobuz tools, e.g. the Raycast extension):

  - Your token: Qobuz has no OAuth, so you paste the `X-User-Auth-Token` your browser sends
    while you're signed in at play.qobuz.com. No password is ever handled.
  - The app id: every API call also names an app. We use the web player's, read from its
    JavaScript bundle (`fetch_app_id`), and fetch it again if Qobuz rejects it.

Both are kept in backend/qobuz.json (git-ignored; see QOBUZ_SETTINGS in config.py), on your
machine only. Tokens expire now and then: when one does, "Open in Qobuz" falls back to the store
search and the header asks you to reconnect.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

import httpx

from .. import config
from ..normalize import match_key

API = "https://www.qobuz.com/api.json/0.2"
PLAY = "https://play.qobuz.com"
ALBUM_URL = "https://open.qobuz.com/album/{id}"

_BUNDLE = re.compile(r'<script src="(/resources/[^"]+/bundle\.js)"')
_APP_ID = re.compile(r'production:\{api:\{appId:"(\d+)"')

# item id -> Qobuz album id ("" = searched, not found), so a second click doesn't search again.
_album_ids: dict[int, str] = {}


class QobuzError(Exception):
    pass


class NotConnected(QobuzError):
    pass


@dataclass
class Credentials:
    token: str
    app_id: str | None = None


# ---------------------------------------------------------------- stored login


def load() -> Credentials | None:
    try:
        data = json.loads(config.QOBUZ_SETTINGS.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return Credentials(token=data["token"], app_id=data.get("app_id")) if data.get("token") else None


def save(creds: Credentials) -> None:
    config.QOBUZ_SETTINGS.write_text(json.dumps({"token": creds.token, "app_id": creds.app_id}, indent=2) + "\n")
    config.QOBUZ_SETTINGS.chmod(0o600)  # it's a login: readable by you only
    _album_ids.clear()


def forget() -> None:
    config.QOBUZ_SETTINGS.unlink(missing_ok=True)
    _album_ids.clear()


# ---------------------------------------------------------------- API


def _get(url: str, **kw) -> httpx.Response:
    try:
        return httpx.get(
            url, headers={"User-Agent": config.FETCH_USER_AGENT, **kw.pop("headers", {})},
            timeout=config.FETCH_TIMEOUT_SECONDS, follow_redirects=True, **kw,
        )
    except httpx.HTTPError as e:
        raise QobuzError(f"Couldn't reach Qobuz: {e}") from e


def fetch_app_id() -> str:
    """The web player's app id, from the JavaScript bundle its login page loads."""
    page = _get(f"{PLAY}/login").text
    bundle = _BUNDLE.search(page)
    if not bundle:
        raise QobuzError("Couldn't find the Qobuz web player's script; Qobuz may have changed its site.")
    found = _APP_ID.search(_get(f"{PLAY}{bundle.group(1)}").text)
    if not found:
        raise QobuzError("Couldn't find the app id in the Qobuz web player's script; Qobuz may have changed it.")
    return found.group(1)


def _api(creds: Credentials, path: str, params: dict) -> dict:
    """Call the API, fetching (or refreshing) the app id if needed. Saves a newly found app id."""
    for attempt in range(2):
        if not creds.app_id or attempt:
            creds.app_id = fetch_app_id()
            if load() is not None:
                save(creds)
        resp = _get(f"{API}/{path}", params=params, headers={"X-App-Id": creds.app_id, "X-User-Auth-Token": creds.token})
        if resp.status_code == 400 and not attempt:
            continue  # a 400 can mean the app id went stale: fetch it again, once
        if resp.status_code == 401:
            raise QobuzError("Qobuz didn't accept your token; it may have expired. Connect Qobuz again.")
        if resp.status_code >= 400:
            raise QobuzError(f"Qobuz answered HTTP {resp.status_code}.")
        return resp.json()
    raise QobuzError("Qobuz rejected the web player's app id.")


def connect(token: str) -> Credentials:
    """Check a pasted token works, then keep it."""
    creds = Credentials(token=token.strip())
    if not creds.token:
        raise QobuzError("Paste your Qobuz token.")
    _api(creds, "favorite/getUserFavorites", {"type": "albums", "limit": 1})
    save(creds)
    return creds


def find_album(creator: str, title: str, creds: Credentials) -> str | None:
    """The Qobuz album id for this creator + title, or None if Qobuz doesn't have it."""
    data = _api(creds, "catalog/search", {"query": f"{creator} {title}", "limit": 10})
    albums = (data.get("albums") or {}).get("items") or []
    want = match_key(creator, title)
    want_title = want.split("|", 1)[1]
    exact = title_only = None
    for a in albums:
        artist = (a.get("artist") or {}).get("name") or ""
        key = match_key(artist, a.get("title") or "")
        if key == want:
            exact = exact or a
        elif key.split("|", 1)[1] == want_title:
            title_only = title_only or a  # same title, artist credited differently ("X & Y")
    best = exact or title_only
    return str(best["id"]) if best else None


def album_url(item_id: int, creator: str, title: str) -> str | None:
    """Direct link to the album in Qobuz, or None if it isn't found. Raises NotConnected / QobuzError."""
    creds = load()
    if creds is None:
        raise NotConnected("Qobuz isn't connected.")
    if item_id not in _album_ids:
        _album_ids[item_id] = find_album(creator, title, creds) or ""
    album_id = _album_ids[item_id]
    return ALBUM_URL.format(id=album_id) if album_id else None
