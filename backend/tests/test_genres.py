from app.genres import fiction_for_genre, fiction_from_text, genre_from_title, normalize_genre, resolve


def test_normalize_genre():
    assert normalize_genre("LITERARY FICTION") == normalize_genre("literary fiction") == "Literary fiction"
    assert normalize_genre("  EXPOSÉ ") == "Exposé"
    assert normalize_genre("") is None and normalize_genre(None) is None


def test_genre_from_list_title():
    assert genre_from_title("Top 10 Crime Fiction Books of 2026", "book") == "Crime fiction"
    assert genre_from_title("The Best True Crime of 2026", "book") == "True crime"
    assert genre_from_title("Best Sci-Fi Novels of the Year", "book") == "Science fiction"
    assert genre_from_title("The 10 Best Memoirs of 2026", "book") == "Memoir"
    assert genre_from_title("Best YA Books of 2026", "book") == "Young adult"
    assert genre_from_title("100 Notable Books of 2026", "book") is None
    assert genre_from_title("The 100 Best Books in History", "book") is None
    assert genre_from_title("The 25 Best Hip-Hop Albums of 2026", "album") == "Hip-hop"
    assert genre_from_title("The 50 Best Albums of 2026", "album") is None


def test_fiction_from_text_and_genre():
    assert fiction_from_text("Nonfiction") is False and fiction_from_text("Non-Fiction") is False
    assert fiction_from_text("Fiction") is True and fiction_from_text("Best Novels of 2026") is True
    assert fiction_from_text("Best Books of 2026") is None
    assert fiction_for_genre("Memoir") is False and fiction_for_genre("Mystery") is True
    assert fiction_for_genre("Heist novel") is True  # not in the vocabulary, but says "novel"
    assert fiction_for_genre("Poetry") is None and fiction_for_genre(None) is None


def test_resolve_prefers_the_entry_then_the_list():
    assert resolve(True, "Memoir", None, "Crime fiction", True) == ("Memoir", False)  # entry's genre wins
    assert resolve(True, None, None, "Crime fiction", None) == ("Crime fiction", True)  # list fills both
    assert resolve(True, "Poetry", True, None, False) == ("Poetry", True)  # page said fiction
    assert resolve(True, None, None, None, None) == (None, None)
    assert resolve(False, "hip-hop", True, None, None) == ("Hip-hop", None)  # music has no fiction
