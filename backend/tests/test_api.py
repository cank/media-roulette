def _import(client, url, entries, title="List", kind="album"):
    r = client.post("/api/sources", json={"url": url, "kind": kind, "list_title": title, "entries": entries})
    assert r.status_code == 201, r.text
    return r.json()


def test_import_merges_albums_across_lists(client):
    _import(client, "https://a.com/2025", [
        {"creator": "Artist A", "title": "Album A", "rank": 1, "release_year": 2025},
        {"creator": "Artist B", "title": "Album B", "rank": 2},
    ])
    res = _import(client, "https://b.com/2025", [
        {"creator": "artist a", "title": "Album A (Deluxe Edition)", "rank": 7},
        {"creator": "Artist C", "title": "Album C", "rank": 1},
    ])
    assert res["items_created"] == 1 and res["items_matched"] == 1

    page = client.get("/api/items").json()
    assert page["total"] == 3
    a = next(x for x in page["items"] if x["title"] == "Album A")
    assert [(ap["site_name"], ap["rank"]) for ap in a["appearances"]] == [("a.com", 1), ("b.com", 7)]
    assert a["release_year"] == 2025
    assert a["search_text"] == "Artist A – Album A"
    assert any(l["id"] == "spotify" and "Artist%20A%20Album%20A" in l["url"] for l in a["links"])

    # re-importing a list updates it rather than duplicating it
    _import(client, "https://a.com/2025", [{"creator": "Artist A", "title": "Album A", "rank": 3}])
    sources = client.get("/api/sources").json()
    assert len(sources) == 2
    a = client.get(f"/api/items/{a['id']}").json()
    assert {ap["rank"] for ap in a["appearances"]} == {3, 7}


def test_pick_log_flow_and_random_excludes_listened(client):
    _import(client, "https://a.com/x", [
        {"creator": "Artist A", "title": "Album A"},
        {"creator": "Artist B", "title": "Album B"},
    ])
    assert client.get("/api/picks/pending").json() is None

    album = client.get("/api/items/random", params={"kind": "album"}).json()
    pick = client.post("/api/picks", json={"item_id": album["id"], "service": "spotify"}).json()
    pending = client.get("/api/picks/pending").json()
    assert pending["id"] == pick["id"] and pending["item"]["id"] == album["id"]

    r = client.post("/api/entries", json={
        "item_id": album["id"], "pick_id": pick["id"], "consumed_on": "2026-03-04",
        "rating": "loved", "review": "  Grew on me.  ",
    })
    assert r.status_code == 201, r.text
    entry = r.json()
    assert entry["rating"] == "loved" and entry["review"] == "Grew on me."
    assert entry["item"]["rating"] == "loved" and entry["item"]["log_count"] == 1
    assert entry["item"]["last_consumed_on"] == "2026-03-04"
    assert client.get("/api/picks/pending").json() is None
    assert client.get("/api/picks").json()[0]["entry_id"] == entry["id"]

    # the logged album is no longer offered by default
    for _ in range(10):
        assert client.get("/api/items/random", params={"kind": "album"}).json()["id"] != album["id"]
    assert client.get("/api/items", params={"status": "logged"}).json()["total"] == 1
    assert client.get("/api/items", params={"status": "loved"}).json()["total"] == 1
    assert client.get("/api/items", params={"status": "liked"}).json()["total"] == 0
    assert client.get("/api/items", params={"status": "unlogged"}).json()["total"] == 1

    # logging straight from the library (no pick) works too, with nothing but the album
    other = client.get("/api/items/random", params={"kind": "album"}).json()
    r = client.post("/api/entries", json={"item_id": other["id"]})
    assert r.status_code == 201
    assert r.json()["item"]["rating"] is None and r.json()["item"]["log_count"] == 1
    assert client.get("/api/items/random", params={"kind": "album"}).status_code == 404
    assert client.get("/api/items/random", params={"kind": "album", "include_logged": True}).status_code == 200
    assert client.get("/api/items", params={"status": "unrated"}).json()["total"] == 1

    stats = client.get("/api/stats", params={"kind": "album"}).json()
    assert stats == {"kind": "album", "items": 2, "sources": 1, "logged": 2, "entries": 2, "loved": 1, "liked": 0, "disliked": 0}


def test_rating_must_be_a_known_tier(client):
    _import(client, "https://a.com/x", [{"creator": "A", "title": "One"}])
    (album,) = client.get("/api/items").json()["items"]
    for bad in ("meh", 4, "LOVED", ""):
        assert client.post("/api/entries", json={"item_id": album["id"], "rating": bad}).status_code == 422
    for good in ("loved", "liked", "disliked", None):
        assert client.post("/api/entries", json={"item_id": album["id"], "rating": good}).status_code == 201


def test_relisten_edit_and_delete_entries(client):
    _import(client, "https://a.com/x", [{"creator": "A", "title": "One"}])
    (album,) = client.get("/api/items").json()["items"]
    first = client.post("/api/entries", json={"item_id": album["id"], "consumed_on": "2026-01-10", "rating": "disliked"}).json()
    second = client.post("/api/entries", json={"item_id": album["id"], "consumed_on": "2026-02-20", "rating": "loved"}).json()
    undated = client.post("/api/entries", json={"item_id": album["id"]}).json()

    a = client.get(f"/api/items/{album['id']}").json()
    assert a["log_count"] == 3 and a["last_consumed_on"] == "2026-02-20"
    assert [e["id"] for e in a["entries"]] == [second["id"], first["id"], undated["id"]]  # newest first, undated last
    assert a["rating"] == "loved"  # your current take = the latest dated entry

    diary = client.get("/api/entries").json()
    assert diary["total"] == 3 and [e["id"] for e in diary["items"]] == [second["id"], first["id"], undated["id"]]
    assert diary["items"][0]["item"]["title"] == "One"

    # edit: change the date so the first listen becomes the latest, and clear its rating
    r = client.patch(f"/api/entries/{first['id']}", json={"consumed_on": "2026-03-01", "rating": None, "review": "Re-rated"})
    assert r.status_code == 200 and r.json()["rating"] is None and r.json()["review"] == "Re-rated"
    a = client.get(f"/api/items/{album['id']}").json()
    assert a["rating"] is None and a["last_consumed_on"] == "2026-03-01"

    assert client.delete(f"/api/entries/{first['id']}").status_code == 204
    assert client.delete(f"/api/entries/{first['id']}").status_code == 404
    a = client.get(f"/api/items/{album['id']}").json()
    assert a["log_count"] == 2 and a["rating"] == "loved"

    assert client.get("/api/items", params={"sort": "rating"}).json()["items"][0]["id"] == album["id"]


def test_logging_from_library_resolves_pending_pick(client):
    _import(client, "https://a.com/x", [{"creator": "A", "title": "One"}])
    (album,) = client.get("/api/items").json()["items"]
    pick = client.post("/api/picks", json={"item_id": album["id"], "service": "spotify"}).json()
    entry = client.post("/api/entries", json={"item_id": album["id"], "rating": "disliked"}).json()
    assert client.get("/api/picks/pending").json() is None
    assert client.get("/api/picks").json()[0]["entry_id"] == entry["id"]

    # deleting the entry doesn't bring the prompt back
    client.delete(f"/api/entries/{entry['id']}")
    assert client.get("/api/picks/pending").json() is None
    hist = client.get("/api/picks").json()[0]
    assert hist["id"] == pick["id"] and hist["entry_id"] is None and hist["skipped_at"] is not None

    # a pick can't be logged twice, nor for another album
    p2 = client.post("/api/picks", json={"item_id": album["id"]}).json()
    client.post("/api/entries", json={"item_id": album["id"], "pick_id": p2["id"]})
    assert client.post("/api/entries", json={"item_id": album["id"], "pick_id": p2["id"]}).status_code == 409


def test_new_pick_supersedes_unrated_one(client):
    _import(client, "https://a.com/x", [
        {"creator": "A", "title": "One"},
        {"creator": "B", "title": "Two"},
    ])
    ids = [a["id"] for a in client.get("/api/items").json()["items"]]
    p1 = client.post("/api/picks", json={"item_id": ids[0]}).json()
    p2 = client.post("/api/picks", json={"item_id": ids[1]}).json()
    assert client.get("/api/picks/pending").json()["id"] == p2["id"]
    hist = {p["id"]: p for p in client.get("/api/picks").json()}
    assert hist[p1["id"]]["skipped_at"] is not None


def test_delete_source_keeps_rated_items(client):
    src = _import(client, "https://a.com/x", [
        {"creator": "A", "title": "One"},
        {"creator": "B", "title": "Two"},
    ])["source"]
    one = next(a for a in client.get("/api/items").json()["items"] if a["title"] == "One")
    client.post("/api/entries", json={"item_id": one["id"], "rating": "liked"})

    assert client.delete(f"/api/sources/{src['id']}").status_code == 204
    titles = [a["title"] for a in client.get("/api/items").json()["items"]]
    assert titles == ["One"]


def test_preview_with_pasted_text(client):
    text = "1. Artist A – Album A\n2. Artist B – Album B\n3. Artist C – Album C\n"
    r = client.post("/api/sources/preview", json={"url": "https://example.com/best-of-2023", "content": text})
    body = r.json()
    assert r.status_code == 200, body
    assert body["list_year"] == 2023
    assert [e["creator"] for e in body["entries"]] == ["Artist A", "Artist B", "Artist C"]


def test_edit_album_conflict(client):
    _import(client, "https://a.com/x", [{"creator": "A", "title": "One"}, {"creator": "B", "title": "Two"}])
    items = client.get("/api/items").json()["items"]
    r = client.patch(f"/api/items/{items[1]['id']}", json={"creator": "A", "title": "one"})
    assert r.status_code == 409
    r = client.patch(f"/api/items/{items[1]['id']}", json={"release_year": 1999})
    assert r.json()["release_year"] == 1999


def _items(client, **params):
    return client.get("/api/items", params={"limit": 500, **params}).json()["items"]


def test_same_title_different_years_are_different_items(client):
    # Chanel Beads released two albums called "Your Day Will Come" (2024, 2026).
    _import(client, "https://a.com/2024", [{"creator": "Chanel Beads", "title": "Your Day Will Come", "rank": 46, "release_year": 2024}])
    res = _import(client, "https://a.com/2026", [{"creator": "Chanel Beads", "title": "Your Day Will Come", "rank": 47, "release_year": 2026}])
    assert res["items_created"] == 1

    albums = sorted(_items(client), key=lambda a: a["release_year"])
    assert [(a["release_year"], [ap["rank"] for ap in a["appearances"]]) for a in albums] == [(2024, [46]), (2026, [47])]


def test_unknown_year_still_merges_and_fills_in_year(client):
    _import(client, "https://a.com/decade", [{"creator": "Artist", "title": "Album", "rank": 3}])
    res = _import(client, "https://b.com/2025", [{"creator": "Artist", "title": "Album", "rank": 1, "release_year": 2025}])
    assert res["items_matched"] == 1
    (album,) = _items(client)
    assert album["release_year"] == 2025 and len(album["appearances"]) == 2

    # A later year-less entry joins the newest same-named album.
    _import(client, "https://c.com/x", [{"creator": "Artist", "title": "Album", "release_year": 2010}])
    _import(client, "https://d.com/all-time", [{"creator": "Artist", "title": "Album"}])
    by_year = {a["release_year"]: a for a in _items(client)}
    assert {ap["site_name"] for ap in by_year[2025]["appearances"]} == {"a.com", "b.com", "d.com"}


def test_reimport_replaces_the_list(client):
    _import(client, "https://a.com/x", [
        {"creator": "A", "title": "Keep", "rank": 1},
        {"creator": "B", "title": "Drop", "rank": 2},
        {"creator": "C", "title": "Rated", "rank": 3},
    ])
    rated = next(a for a in _items(client) if a["title"] == "Rated")
    client.post("/api/entries", json={"item_id": rated["id"], "rating": "loved"})

    _import(client, "https://a.com/x", [{"creator": "A", "title": "Keep", "rank": 5}])
    albums = {a["title"]: a for a in _items(client)}
    assert set(albums) == {"Keep", "Rated"}  # unrated "Drop" is gone; rated album kept
    assert albums["Keep"]["appearances"][0]["rank"] == 5
    assert albums["Rated"]["appearances"] == []


def test_edit_conflict_considers_year(client):
    _import(client, "https://a.com/x", [
        {"creator": "A", "title": "Same", "release_year": 2024},
        {"creator": "A", "title": "Same", "release_year": 2026},
    ])
    old, new = sorted(_items(client), key=lambda a: a["release_year"])
    r = client.patch(f"/api/items/{new['id']}", json={"release_year": 2024})
    assert r.status_code == 409
    assert client.get(f"/api/items/{new['id']}").json()["release_year"] == 2026  # unchanged
    assert client.patch(f"/api/items/{new['id']}", json={"release_year": 2027}).status_code == 200


def test_sort_by_rating_and_status_filters(client):
    _import(client, "https://a.com/x", [
        {"creator": "A", "title": "Loved"}, {"creator": "B", "title": "Liked"},
        {"creator": "C", "title": "Disliked"}, {"creator": "D", "title": "Unrated"}, {"creator": "E", "title": "New"},
    ])
    by_title = {a["title"]: a["id"] for a in _items(client)}
    for title in ("Loved", "Liked", "Disliked"):
        client.post("/api/entries", json={"item_id": by_title[title], "rating": title.lower()})
    client.post("/api/entries", json={"item_id": by_title["Unrated"]})

    ordered = [a["title"] for a in _items(client, sort="rating")]
    assert ordered == ["Loved", "Liked", "Disliked", "Unrated", "New"]  # then by artist
    for status, expected in [("loved", ["Loved"]), ("liked", ["Liked"]), ("disliked", ["Disliked"]),
                             ("unrated", ["Unrated"]), ("unlogged", ["New"])]:
        assert [a["title"] for a in _items(client, status=status)] == expected
    assert client.get("/api/stats").json() == {
        "kind": None, "items": 5, "sources": 1, "logged": 4, "entries": 4, "loved": 1, "liked": 1, "disliked": 1,
    }


def test_books_are_their_own_kind(client):
    # Same creator + title as an album, but a book: a different item, in a different library.
    _import(client, "https://a.com/albums", [{"creator": "Patti Smith", "title": "Horses", "release_year": 1975}])
    res = _import(client, "https://a.com/books", [
        {"creator": "Patti Smith", "title": "Horses", "rank": 1},
        {"creator": "Percival Everett", "title": "James", "rank": 2, "release_year": 2024},
    ], kind="book")
    assert res["items_created"] == 2 and res["source"]["kind"] == "book"

    assert client.get("/api/items").json()["total"] == 3
    books = client.get("/api/items", params={"kind": "book"}).json()["items"]
    assert [(b["kind"], b["creator"], b["title"]) for b in books] == [
        ("book", "Patti Smith", "Horses"), ("book", "Percival Everett", "James"),
    ]
    horses = books[0]
    assert horses["search_text"] == "Patti Smith – Horses"
    assert [l["id"] for l in horses["links"]][:2] == ["goodreads", "storygraph"]
    assert "goodreads.com/search?q=Patti+Smith+Horses" in horses["links"][0]["url"]
    album = client.get("/api/items", params={"kind": "album"}).json()["items"][0]
    assert album["links"][0]["id"] == "spotify"

    # per-kind views: random, years, sources, stats, diary
    for _ in range(5):
        assert client.get("/api/items/random", params={"kind": "book"}).json()["kind"] == "book"
    assert client.get("/api/items/years", params={"kind": "book"}).json() == [2024]
    assert client.get("/api/items/years", params={"kind": "album"}).json() == [1975]
    assert [s["kind"] for s in client.get("/api/sources", params={"kind": "book"}).json()] == ["book"]
    client.post("/api/entries", json={"item_id": horses["id"], "rating": "loved", "consumed_on": "2026-01-02"})
    assert client.get("/api/stats", params={"kind": "book"}).json()["logged"] == 1
    assert client.get("/api/stats", params={"kind": "album"}).json()["logged"] == 0
    assert client.get("/api/entries", params={"kind": "album"}).json()["total"] == 0
    assert client.get("/api/entries", params={"kind": "book"}).json()["items"][0]["item"]["kind"] == "book"

    # a list keeps its kind; unknown kinds are rejected
    r = client.post("/api/sources", json={"url": "https://a.com/books", "kind": "album", "list_title": "x",
                                          "entries": [{"creator": "A", "title": "B"}]})
    assert r.status_code == 409
    assert client.get("/api/items", params={"kind": "movie"}).status_code == 422
    assert client.get("/api/items/random").status_code == 422  # kind is required here


def test_media_types(client):
    types = client.get("/api/media-types").json()
    assert [t["kind"] for t in types] == ["album", "book"]
    book = types[1]
    assert (book["label"], book["noun"], book["creator_label"], book["verb"], book["again"]) == (
        "Books", "book", "Author", "read", "Reread")
    assert all("{q}" in s["url"] or "{q_path}" in s["url"] for s in book["services"])


def test_preview_book_list_pasted(client):
    text = "1. James, by Percival Everett\n2. Martyr! by Kaveh Akbar\n3. All Fours by Miranda July\n"
    r = client.post("/api/sources/preview", json={"url": "https://example.com/best-books-2024", "kind": "book", "content": text})
    body = r.json()
    assert r.status_code == 200, body
    assert body["kind"] == "book" and body["list_year"] == 2024
    assert [(e["creator"], e["title"]) for e in body["entries"]] == [
        ("Percival Everett", "James"), ("Kaveh Akbar", "Martyr!"), ("Miranda July", "All Fours"),
    ]


def test_genre_and_fiction_from_list_and_entries(client):
    body = {
        "url": "https://example.com/best-crime-2026",
        "kind": "book",
        "list_title": "Top 10 Crime Fiction Books of 2026",
        "list_genre": "Crime fiction",
        "list_fiction": True,
        "entries": [
            {"creator": "Tana French", "title": "The Keeper"},  # takes the list's
            {"creator": "Rachel Aviv", "title": "You Won't Get Free of It", "genre": "MEMOIR"},  # its own
        ],
    }
    r = client.post("/api/sources", json=body)
    assert r.status_code == 201, r.text
    assert (r.json()["source"]["genre"], r.json()["source"]["fiction"]) == ("Crime fiction", True)
    got = {i["title"]: (i["genre"], i["fiction"]) for i in _items(client, kind="book")}
    assert got == {"The Keeper": ("Crime fiction", True), "You Won't Get Free of It": ("Memoir", False)}

    # Another list doesn't overwrite what's known, and filters find each.
    _import(client, "https://example.com/notable", [{"creator": "Tana French", "title": "The Keeper", "genre": "Thriller"}], kind="book")
    assert [i["genre"] for i in _items(client, kind="book", fiction=True)] == ["Crime fiction"]
    assert [i["title"] for i in _items(client, kind="book", genre="memoir")] == ["You Won't Get Free of It"]
    assert client.get("/api/items/genres", params={"kind": "book"}).json() == ["Crime fiction", "Memoir"]
    pulled = client.get("/api/items/random", params={"kind": "book", "fiction": False}).json()
    assert pulled["title"] == "You Won't Get Free of It"


def test_preview_reads_genre_from_list_title(client):
    text = "1. The Keeper, by Tana French\n2. Heather, by Caitlin Mullen\n"
    r = client.post(
        "/api/sources/preview",
        json={"url": "https://example.com/best-mysteries-2026", "kind": "book", "content": text},
    ).json()
    # No <title> in pasted text, so the list's name (and genre) comes from the URL.
    assert (r["list_genre"], r["list_fiction"]) == ("Mystery", None)
    assert [e["genre"] for e in r["entries"]] == [None, None]  # the list's genre applies on save


def test_edit_genre_and_fiction(client):
    _import(client, "https://example.com/b", [{"creator": "Ann Patchett", "title": "Whistler"}], kind="book")
    _import(client, "https://example.com/a", [{"creator": "Tinashe", "title": "Popstar"}])
    book = _items(client, kind="book")[0]
    r = client.patch(f"/api/items/{book['id']}", json={"genre": "literary FICTION", "fiction": True})
    assert (r.json()["genre"], r.json()["fiction"]) == ("Literary fiction", True)
    r = client.patch(f"/api/items/{book['id']}", json={"genre": ""})
    assert r.json()["genre"] is None

    album = _items(client, kind="album")[0]
    assert client.patch(f"/api/items/{album['id']}", json={"genre": "Pop"}).json()["genre"] == "Pop"
    assert client.patch(f"/api/items/{album['id']}", json={"fiction": True}).status_code == 422


def test_libby_link_leaves_the_library_for_the_app(client):
    _import(client, "https://example.com/b", [{"creator": "Annie Jacobsen", "title": "Biological War"}], kind="book")
    libby = next(l for l in _items(client, kind="book")[0]["links"] if l["id"] == "libby")
    assert libby["url"] == "https://libbyapp.com/search/{library}/search/query-Annie%20Jacobsen%20Biological%20War/page-1"
    assert libby["setting"]["key"] == "library"
    book_type = client.get("/api/media-types").json()[1]
    assert next(s for s in book_type["services"] if s["id"] == "libby")["setting"]["label"] == "Libby library"
    spotify = next(s for s in client.get("/api/media-types").json()[0]["services"] if s["id"] == "spotify")
    assert spotify["setting"] is None
