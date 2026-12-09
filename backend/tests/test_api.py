def _import(client, url, entries, title="List"):
    r = client.post("/api/sources", json={"url": url, "list_title": title, "entries": entries})
    assert r.status_code == 201, r.text
    return r.json()


def test_import_merges_albums_across_lists(client):
    _import(client, "https://a.com/2025", [
        {"artist": "Artist A", "title": "Album A", "rank": 1, "release_year": 2025},
        {"artist": "Artist B", "title": "Album B", "rank": 2},
    ])
    res = _import(client, "https://b.com/2025", [
        {"artist": "artist a", "title": "Album A (Deluxe Edition)", "rank": 7},
        {"artist": "Artist C", "title": "Album C", "rank": 1},
    ])
    assert res["albums_created"] == 1 and res["albums_matched"] == 1

    page = client.get("/api/albums").json()
    assert page["total"] == 3
    a = next(x for x in page["items"] if x["title"] == "Album A")
    assert [(ap["site_name"], ap["rank"]) for ap in a["appearances"]] == [("a.com", 1), ("b.com", 7)]
    assert a["release_year"] == 2025
    assert a["search_text"] == "Artist A – Album A"
    assert any(l["id"] == "spotify" and "Artist%20A%20Album%20A" in l["url"] for l in a["links"])

    # re-importing a list updates it rather than duplicating it
    _import(client, "https://a.com/2025", [{"artist": "Artist A", "title": "Album A", "rank": 3}])
    sources = client.get("/api/sources").json()
    assert len(sources) == 2
    a = client.get(f"/api/albums/{a['id']}").json()
    assert {ap["rank"] for ap in a["appearances"]} == {3, 7}


def test_pick_rate_flow_and_random_excludes_rated(client):
    _import(client, "https://a.com/x", [
        {"artist": "Artist A", "title": "Album A"},
        {"artist": "Artist B", "title": "Album B"},
    ])
    assert client.get("/api/picks/pending").json() is None

    album = client.get("/api/albums/random").json()
    pick = client.post("/api/picks", json={"album_id": album["id"], "service": "spotify"}).json()
    pending = client.get("/api/picks/pending").json()
    assert pending["id"] == pick["id"] and pending["album"]["id"] == album["id"]

    rated = client.post(f"/api/picks/{pick['id']}/rating", json={"rating": "up"}).json()
    assert rated["rating"] == 1 and rated["album"]["thumbs_up"] == 1
    assert client.get("/api/picks/pending").json() is None

    # the rated album is no longer offered by default
    for _ in range(10):
        assert client.get("/api/albums/random").json()["id"] != album["id"]
    assert client.get("/api/albums", params={"rated": "up"}).json()["total"] == 1
    assert client.get("/api/albums", params={"rated": "unrated"}).json()["total"] == 1

    other = client.get("/api/albums/random").json()
    p2 = client.post("/api/picks", json={"album_id": other["id"], "service": "copy"}).json()
    client.post(f"/api/picks/{p2['id']}/rating", json={"rating": "down"})
    r = client.get("/api/albums/random")
    assert r.status_code == 404
    assert client.get("/api/albums/random", params={"include_rated": True}).status_code == 200

    stats = client.get("/api/stats").json()
    assert stats == {"albums": 2, "sources": 1, "rated": 2, "thumbs_up": 1, "thumbs_down": 1}


def test_new_pick_supersedes_unrated_one(client):
    _import(client, "https://a.com/x", [
        {"artist": "A", "title": "One"},
        {"artist": "B", "title": "Two"},
    ])
    ids = [a["id"] for a in client.get("/api/albums").json()["items"]]
    p1 = client.post("/api/picks", json={"album_id": ids[0]}).json()
    p2 = client.post("/api/picks", json={"album_id": ids[1]}).json()
    assert client.get("/api/picks/pending").json()["id"] == p2["id"]
    hist = {p["id"]: p for p in client.get("/api/picks").json()}
    assert hist[p1["id"]]["skipped_at"] is not None


def test_delete_source_keeps_rated_albums(client):
    src = _import(client, "https://a.com/x", [
        {"artist": "A", "title": "One"},
        {"artist": "B", "title": "Two"},
    ])["source"]
    one = next(a for a in client.get("/api/albums").json()["items"] if a["title"] == "One")
    p = client.post("/api/picks", json={"album_id": one["id"]}).json()
    client.post(f"/api/picks/{p['id']}/rating", json={"rating": "up"})

    assert client.delete(f"/api/sources/{src['id']}").status_code == 204
    titles = [a["title"] for a in client.get("/api/albums").json()["items"]]
    assert titles == ["One"]


def test_preview_with_pasted_text(client):
    text = "1. Artist A – Album A\n2. Artist B – Album B\n3. Artist C – Album C\n"
    r = client.post("/api/sources/preview", json={"url": "https://example.com/best-of-2023", "content": text})
    body = r.json()
    assert r.status_code == 200, body
    assert body["list_year"] == 2023
    assert [e["artist"] for e in body["entries"]] == ["Artist A", "Artist B", "Artist C"]


def test_edit_album_conflict(client):
    _import(client, "https://a.com/x", [{"artist": "A", "title": "One"}, {"artist": "B", "title": "Two"}])
    items = client.get("/api/albums").json()["items"]
    r = client.patch(f"/api/albums/{items[1]['id']}", json={"artist": "A", "title": "one"})
    assert r.status_code == 409
    r = client.patch(f"/api/albums/{items[1]['id']}", json={"release_year": 1999})
    assert r.json()["release_year"] == 1999
