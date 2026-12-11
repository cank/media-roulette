"""Text clean-up used to decide whether two list entries are the same item."""

import re
import unicodedata

_EDITION = re.compile(
    r"\s*[\(\[][^\)\]]*\b(deluxe|expanded|edition|remaster(ed)?|anniversary|bonus)\b[^\)\]]*[\)\]]\s*$",
    re.I,
)
_NON_WORD = re.compile(r"[^\w\s]")
_SPACES = re.compile(r"\s+")


def clean_text(s: str) -> str:
    """Tidy whitespace and stray quote marks for display."""
    s = unicodedata.normalize("NFKC", s)
    s = _SPACES.sub(" ", s).strip()
    s = s.strip(" \"'“”‘’«»*")
    s = s.rstrip(":,;–—").rstrip(" -").strip()
    return s


_SMALL_WORDS = frozenset("a an and as at but by for from in nor of on or the to vs with".split())
_ROMAN = re.compile(r"^(?=[IVX]{2})X{0,3}(IX|IV|V?I{0,3})$")  # "II" … "XXXIX"
_WORD = re.compile(r"\S+")


def is_shouting(s: str) -> bool:
    letters = [c for c in s if c.isalpha()]
    return len(letters) >= 2 and not any(c.islower() for c in letters)


def unshout(s: str) -> str:
    """Title-case text written in ALL CAPS ("THE END OF EVERYTHING" -> "The End of Everything").

    Some publications set titles in capitals (the NYT Book Review does). Text with any
    lowercase letters is returned unchanged. Callers should only apply this when capitals
    are the page's house style, since some titles are capitalised on purpose ("GNX").
    """
    if not is_shouting(s):
        return s
    words = _WORD.findall(s)

    def fix(i: int, w: str) -> str:
        core = w.strip("\"'“”‘’()[]:,.!?")
        if _ROMAN.match(core):
            return w  # "ROCKY II"
        if 0 < i < len(words) - 1 and core.lower() in _SMALL_WORDS and not words[i - 1].endswith(":"):
            return w.lower()
        # Capitalise each hyphenated part, but not letters after an apostrophe ("KOREA’S").
        return "-".join(p[:1].upper() + p[1:].lower() for p in w.lower().split("-"))

    out = [fix(i, w) for i, w in enumerate(words)]
    # A word that opens with "(" or a quote still needs its first letter capitalised.
    out = [re.sub(r"^([\"'“‘(\[]+)(\w)", lambda m: m.group(1) + m.group(2).upper(), w) for w in out]
    return " ".join(out)


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.lower().replace("&", " and ")
    s = _NON_WORD.sub(" ", s)
    return _SPACES.sub(" ", s).strip()


def match_key(creator: str, title: str) -> str:
    a = _fold(creator)
    if a.startswith("the "):
        a = a[4:]
    t = _fold(_EDITION.sub("", title))
    return f"{a}|{t}"
