"""ORM -> response-model conversion that needs computed fields."""

from .models import Album, Pick, Source
from .schemas import AlbumOut, AppearanceOut, PickOut, ServiceLink, SourceOut
from .services.music_links import links_for, search_text


def album_out(album: Album) -> AlbumOut:
    rated = sorted((p for p in album.picks if p.rating is not None), key=lambda p: p.rated_at)
    apps = sorted(album.appearances, key=lambda a: (a.rank is None, a.rank or 0, a.source.site_name))
    return AlbumOut(
        id=album.id,
        artist=album.artist,
        title=album.title,
        release_year=album.release_year,
        appearances=[
            AppearanceOut(
                source_id=a.source_id,
                site_name=a.source.site_name,
                list_title=a.source.list_title,
                url=a.source.url,
                rank=a.rank,
            )
            for a in apps
        ],
        thumbs_up=sum(1 for p in rated if p.rating == 1),
        thumbs_down=sum(1 for p in rated if p.rating == -1),
        last_rating=rated[-1].rating if rated else None,
        links=[ServiceLink(**link) for link in links_for(album.artist, album.title)],
        search_text=search_text(album.artist, album.title),
    )


def pick_out(pick: Pick) -> PickOut:
    return PickOut(
        id=pick.id,
        service=pick.service,
        opened_at=pick.opened_at,
        rating=pick.rating,
        rated_at=pick.rated_at,
        skipped_at=pick.skipped_at,
        album=album_out(pick.album),
    )


def source_out(source: Source, album_count: int) -> SourceOut:
    out = SourceOut.model_validate(source)
    out.album_count = album_count
    return out
