"""Qobuz sign-in and direct album links, against a fake Qobuz (no network)."""

import json

import httpx
import pytest

from app import config
from app.services import qobuz

LOGIN_PAGE = '<html><script src="/resources/8.1.0-b012/bundle.js"></script></html>'
ALBUMS = [
    {"id": "decoy1", "title": "Popstar (Remix EP)", "artist": {"name": "Tinashe"}},
    {"id": "decoy2", "title": "Popstar", "artist": {"name": "Somebody Else"}},
    {"id": "right", "title": "Popstar", "artist": {"name": "Tinashe"}},
]


class FakeQobuz:
    def __init__(self):
        self.app_ids = ["111111111"]  # what the bundle says, in turn
        self.accepted_app_id = "111111111"
        self.searches = 0

    def get(self, url, params=None, headers=None, **_):
        headers = headers or {}
        if url.endswith("/login"):
            return httpx.Response(200, text=LOGIN_PAGE)
        if url.endswith("/bundle.js"):
            app_id = self.app_ids.pop(0) if len(self.app_ids) > 1 else self.app_ids[0]
            return httpx.Response(200, text=f'x={{production:{{api:{{appId:"{app_id}",appSecret:"s"}}}}}}')
        if headers.get("X-App-Id") != self.accepted_app_id:
            return httpx.Response(400, json={"message": "Invalid or missing app_id parameter"})
        if headers.get("X-User-Auth-Token") != "good-token":
            return httpx.Response(401, json={"message": "User authentication is required"})
        if url.endswith("/favorite/getUserFavorites"):
            return httpx.Response(200, json={"albums": {"items": []}})
        if url.endswith("/catalog/search"):
            self.searches += 1
            found = ALBUMS if "Popstar" in params["query"] else []
            return httpx.Response(200, json={"albums": {"items": found}})
        return httpx.Response(404)


@pytest.fixture()
def fake(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "QOBUZ_SETTINGS", tmp_path / "qobuz.json")
    f = FakeQobuz()
    monkeypatch.setattr(httpx, "get", f.get)
    qobuz._album_ids.clear()
    return f


def _album(client, creator, title):
    r = client.post("/api/sources", json={"url": f"https://example.com/{title}", "list_title": "L",
                                          "entries": [{"creator": creator, "title": title}]})
    assert r.status_code == 201, r.text
    return client.get("/api/items", params={"q": title}).json()["items"][0]


def test_sign_in_checks_the_token_and_keeps_it_private(client, fake):
    assert client.get("/api/services/qobuz/login").json()["connected"] is False
    r = client.put("/api/services/qobuz/login", json={"token": "expired"})
    assert r.status_code == 422 and "token" in r.json()["detail"]
    assert not config.QOBUZ_SETTINGS.exists()

    r = client.put("/api/services/qobuz/login", json={"token": " good-token "})
    assert r.json()["connected"] is True
    assert json.loads(config.QOBUZ_SETTINGS.read_text()) == {"token": "good-token", "app_id": "111111111"}
    assert config.QOBUZ_SETTINGS.stat().st_mode & 0o777 == 0o600

    assert client.delete("/api/services/qobuz/login").json()["connected"] is False
    assert not config.QOBUZ_SETTINGS.exists()


def test_direct_link_finds_the_right_album(client, fake):
    item = _album(client, "Tinashe", "Popstar")
    assert client.get(f"/api/items/{item['id']}/direct/qobuz").status_code == 409  # not signed in

    client.put("/api/services/qobuz/login", json={"token": "good-token"})
    r = client.get(f"/api/items/{item['id']}/direct/qobuz")
    assert r.json() == {"url": "https://open.qobuz.com/album/right"}
    client.get(f"/api/items/{item['id']}/direct/qobuz")
    assert fake.searches == 1  # remembered

    missing = _album(client, "Nobody", "Not On Qobuz")
    assert client.get(f"/api/items/{missing['id']}/direct/qobuz").json() == {"url": None}


def test_stale_app_id_is_fetched_again(client, fake):
    client.put("/api/services/qobuz/login", json={"token": "good-token"})
    fake.accepted_app_id = "222222222"  # Qobuz moved on
    fake.app_ids = ["222222222"]
    item = _album(client, "Tinashe", "Popstar")
    assert client.get(f"/api/items/{item['id']}/direct/qobuz").json()["url"].endswith("/right")
    assert json.loads(config.QOBUZ_SETTINGS.read_text())["app_id"] == "222222222"


def test_expired_token_is_reported(client, fake):
    client.put("/api/services/qobuz/login", json={"token": "good-token"})
    config.QOBUZ_SETTINGS.write_text(json.dumps({"token": "now-expired", "app_id": "111111111"}))
    item = _album(client, "Tinashe", "Popstar")
    r = client.get(f"/api/items/{item['id']}/direct/qobuz")
    assert r.status_code == 502 and "expired" in r.json()["detail"]


def test_services_without_login(client):
    assert client.get("/api/services/spotify/login").status_code == 404
    types = client.get("/api/media-types").json()
    qobuz_type = next(s for s in types[0]["services"] if s["id"] == "qobuz")
    assert qobuz_type["login"] is True and "X-User-Auth-Token" in qobuz_type["login_help"]
