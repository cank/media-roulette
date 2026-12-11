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
