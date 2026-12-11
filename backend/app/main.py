from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import config
from .database import get_db, init_db
from .models import LogEntry, MediaItem, Source
from .routers import entries, items, picks, services, sources
from .schemas import Kind, MediaTypeOut, Stats
from .serializers import media_types_out


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Media Roulette API", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(sources.router)
app.include_router(items.router)
app.include_router(picks.router)
app.include_router(entries.router)
app.include_router(services.router)


@app.get("/api/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/media-types", response_model=list[MediaTypeOut])
def media_types() -> list[MediaTypeOut]:
    """The kinds of media the app handles, with the words and services for each."""
    return media_types_out()


@app.get("/api/stats", response_model=Stats)
def stats(kind: Kind | None = None, db: Session = Depends(get_db)) -> Stats:
    def of_kind(stmt):
        return stmt if kind is None else stmt.where(MediaItem.kind == kind)

    current = (
        select(LogEntry.rating)
        .where(LogEntry.item_id == MediaItem.id)
        .order_by(LogEntry.consumed_on.is_(None), LogEntry.consumed_on.desc(), LogEntry.id.desc())
        .limit(1)
        .scalar_subquery()
    )

    def items_rated(tier: str) -> int:
        return db.scalar(of_kind(select(func.count(MediaItem.id)).where(current == tier))) or 0

    return Stats(
        kind=kind,
        items=db.scalar(of_kind(select(func.count(MediaItem.id)))) or 0,
        sources=db.scalar(select(func.count(Source.id)).where(True if kind is None else Source.kind == kind)) or 0,
        logged=db.scalar(of_kind(select(func.count(func.distinct(LogEntry.item_id))).join(MediaItem))) or 0,
        entries=db.scalar(of_kind(select(func.count(LogEntry.id)).join(MediaItem))) or 0,
        loved=items_rated("loved"),
        liked=items_rated("liked"),
        disliked=items_rated("disliked"),
    )
