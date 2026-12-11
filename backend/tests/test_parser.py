from app.normalize import match_key, unshout
from app.services.parser import parse_line, parse_page


def test_parse_line_formats():
    e = parse_line("12. Kendrick Lamar – GNX")
    assert (e.rank, e.creator, e.title) == (12, "Kendrick Lamar", "GNX")

    e = parse_line("#3 Taylor Swift, 'Folklore'")
    assert (e.rank, e.creator, e.title) == (3, "Taylor Swift", "Folklore")

    e = parse_line("Fiona Apple: Fetch the Bolt Cutters (2020)")
    assert (e.rank, e.creator, e.title, e.release_year) == (None, "Fiona Apple", "Fetch the Bolt Cutters", 2020)

    e = parse_line('“Blonde” by Frank Ocean')
    assert (e.creator, e.title) == ("Frank Ocean", "Blonde")

    e = parse_line("5) Jay-Z - The Blueprint")
    assert (e.rank, e.creator, e.title) == (5, "Jay-Z", "The Blueprint")

    # an artist name starting with a number isn't a rank
    e = parse_line("100 gecs – 10,000 gecs")
    assert (e.rank, e.creator) == (None, "100 gecs")


def test_parse_line_rejects_prose():
    assert parse_line("Sign up for our newsletter – it's free") is None
    assert parse_line("This was a year in which many great records came out, and we listened to them all.") is None


def test_parse_headings_page():
    html = """<html><head><title>The 5 Best Albums of 2025 | Example Mag</title>
    <meta property="og:site_name" content="Example Mag"></head><body>
    <nav><li>Home – News</li></nav>
    <h1>The 5 Best Albums of 2025</h1>
    <p>Intro text about the year.</p>
    <h2>5. Artist E – Album E</h2><p>Blurb.</p>
    <h2>4. Artist D – Album D</h2><p>Blurb.</p>
    <h2>3. Artist C – Album C</h2><p>Blurb.</p>
    <h2>2. Artist B – Album B</h2><p>Blurb.</p>
    <h2>1. Artist A – Album A</h2><p>Blurb.</p>
    </body></html>"""
    r = parse_page("https://example.com/best-albums-2025", html)
    assert r.site_name == "Example Mag"
    assert r.list_year == 2025
    assert [e.rank for e in r.entries] == [1, 2, 3, 4, 5]
    assert r.entries[0].creator == "Artist A" and r.entries[0].release_year == 2025
    assert not r.warnings


def test_parse_stacked_and_plain_text():
    text = "Our list\n1.\nBeyoncé\nCowboy Carter\n2.\nCharli xcx\nBrat\n3.\nMk.gee\nTwo Star & the Dream Police\n"
    r = parse_page("https://example.com/2024-list", text)
    assert r.strategy == "stacked"
    assert [(e.rank, e.creator, e.title) for e in r.entries][1] == (2, "Charli xcx", "Brat")


def test_stacked_odd_artist_names():
    text = "44.\nMilan W.\nLeave Another Day\nLong blurb here.\n45.\n454\nCasts of a Dreamer\n46.\nA\nB\n"
    r = parse_page("https://example.com/2024-list", text)
    assert [(e.rank, e.creator) for e in r.entries] == [(44, "Milan W."), (45, "454"), (46, "A")]


def test_parse_jsonld():
    html = """<html><head><script type="application/ld+json">
    {"@context":"https://schema.org","@type":"ItemList","itemListElement":[
      {"@type":"ListItem","position":1,"item":{"@type":"MusicAlbum","name":"Album One","byArtist":{"name":"Band One"}}},
      {"@type":"ListItem","position":2,"item":{"@type":"MusicAlbum","name":"Album Two","byArtist":{"name":"Band Two"}}},
      {"@type":"ListItem","position":3,"name":"Band Three – Album Three"}]}
    </script><title>Best albums of the decade</title></head><body><div>hi</div></body></html>"""
    r = parse_page("https://example.com/decade", html)
    assert r.strategy == "jsonld"
    assert r.list_year is None  # decade lists don't imply a release year
    assert [(e.rank, e.creator) for e in r.entries] == [(1, "Band One"), (2, "Band Two"), (3, "Band Three")]


def test_table_rows():
    html = "<table>" + "".join(
        f"<tr><td>{i}</td><td>Artist {i}</td><td>Album {i}</td></tr>" for i in range(1, 8)
    ) + "</table>"
    r = parse_page("https://example.com/x", html)
    assert len(r.entries) == 7 and r.entries[6].title == "Album 7"


def test_match_key_merges_variants():
    assert match_key("The National", "Boxer") == match_key("National", "Boxer (Deluxe Edition)")
    assert match_key("Beyoncé", "Renaissance") == match_key("Beyonce", "RENAISSANCE")


def test_book_lines_trust_title_by_author():
    e = parse_line("James by Percival Everett", "book")
    assert (e.creator, e.title) == ("Percival Everett", "James")
    e = parse_line("The Safekeep, by Yael van der Wouden (2024)", "book")
    assert (e.creator, e.title, e.release_year) == ("Yael van der Wouden", "The Safekeep", 2024)
    # for music, a bare "X by Y" line is only trusted next to a rank
    assert parse_line("Blonde by Frank Ocean") is None
    assert parse_line("4. Blonde by Frank Ocean").creator == "Frank Ocean"


def test_jsonld_book_author():
    html = """<html><body><script type="application/ld+json">
    {"@type": "ItemList", "itemListElement": [
      {"@type": "ListItem", "position": 1, "item": {"@type": "Book", "name": "James",
        "author": {"@type": "Person", "name": "Percival Everett"}, "datePublished": "2024-03-19"}},
      {"@type": "ListItem", "position": 2, "item": {"@type": "Book", "name": "Martyr!",
        "author": [{"@type": "Person", "name": "Kaveh Akbar"}]}}
    ]}</script><h1>Best books of 2024</h1></body></html>"""
    r = parse_page("https://example.com/books", html, kind="book")
    assert r.strategy == "jsonld" and r.kind == "book"
    assert [(e.rank, e.creator, e.title, e.release_year) for e in r.entries] == [
        (1, "Percival Everett", "James", 2024), (2, "Kaveh Akbar", "Martyr!", 2024)]


def test_book_colon_is_a_subtitle_unless_ranked():
    assert parse_line("Korean Messiah: Kim Il Sung and the Christian Roots of a Cult", "book") is None
    assert parse_line("3. Percival Everett: James", "book").creator == "Percival Everett"
    assert parse_line("Fiona Apple: Fetch the Bolt Cutters").creator == "Fiona Apple"  # albums unchanged


def test_unshout():
    assert unshout("THE END OF EVERYTHING") == "The End of Everything"
    assert unshout("CROSSING THE WINE-DARK SEA") == "Crossing the Wine-Dark Sea"
    assert unshout("NORTH KOREA’S CULT") == "North Korea’s Cult"
    assert unshout("WE (THE PEOPLE OF THE UNITED STATES)") == "We (The People of the United States)"
    assert unshout("ROCKY II") == "Rocky II"
    assert unshout("R.F. Kuang") == "R.F. Kuang"  # has lowercase: left alone


def test_capitals_are_fixed_only_as_house_style():
    shouty = "\n".join(f"{t}, by Someone {i}" for i, t in enumerate(["THE HILL", "KIN", "ETNA", "PARTITA", "RANGE"]))
    r = parse_page("https://example.com/books-2026", shouty, kind="book")
    assert [e.title for e in r.entries] == ["The Hill", "Kin", "Etna", "Partita", "Range"]

    mixed = "1. Kendrick Lamar – GNX\n2. Tinashe – Popstar\n3. Fontaines D.C. – Romance\n4. Charli XCX – Brat\n"
    r = parse_page("https://example.com/albums-2026", mixed)
    assert r.entries[0].title == "GNX"


def test_inline_tags_join_without_spaces():
    html = "<h3><span><strong><a>THE DISAPPEARER</a></strong><strong>S</strong>, by Marlon James</span></h3>"
    html += "".join(f"<h3><strong>BOOK {n}</strong>, by Author {n}</h3>" for n in "ABCD")
    r = parse_page("https://example.com/books", f"<html><body>{html}</body></html>", kind="book")
    assert r.entries[0].title == "The Disappearers"
