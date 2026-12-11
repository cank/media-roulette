"""Runtime settings, read from environment variables."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE_URL = os.getenv("ALBUM_DB_URL", f"sqlite:///{BASE_DIR / 'albums.db'}")

# Comma-separated list of origins allowed to call the API (the Vite dev server by default).
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("ALBUM_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]

FETCH_TIMEOUT_SECONDS = float(os.getenv("ALBUM_FETCH_TIMEOUT", "20"))
FETCH_USER_AGENT = os.getenv(
    "ALBUM_FETCH_USER_AGENT",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0 Safari/537.36",
)

# Your Qobuz login (token + app id) for opening albums directly; see services/qobuz.py.
# Local to this machine and git-ignored.
QOBUZ_SETTINGS = Path(os.getenv("ALBUM_QOBUZ_SETTINGS", str(BASE_DIR / "qobuz.json")))
