from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config
from .database import get_db, init_db
from .models import Album, Pick, Source
from .routers import albums, picks, sources
from .schemas import ServiceLink, Stats
from .services.music_links import SERVICES


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Media Roulette API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(sources.router)
app.include_router(albums.router)
app.include_router(picks.router)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/services", response_model=list[ServiceLink])
def services() -> list[ServiceLink]:
    """Supported music services (url is the template; {q} = search query)."""
    return [ServiceLink(id=i, name=n, url=u) for i, n, u in SERVICES]


@app.get("/api/stats", response_model=Stats)
def stats(db: Session = Depends(get_db)) -> Stats:
    return Stats(
        albums=db.scalar(select(func.count(Album.id))) or 0,
        sources=db.scalar(select(func.count(Source.id))) or 0,
        rated=db.scalar(select(func.count(func.distinct(Pick.album_id))).where(Pick.rating.is_not(None))) or 0,
        thumbs_up=db.scalar(select(func.count(Pick.id)).where(Pick.rating == 1)) or 0,
        thumbs_down=db.scalar(select(func.count(Pick.id)).where(Pick.rating == -1)) or 0,
    )
