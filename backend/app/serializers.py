"""ORM -> response-model conversion that needs computed fields."""

from datetime import date

from .media_types import MEDIA_TYPES, MediaType, ServiceSetting, media_type
from .models import LogEntry, MediaItem, Pick, Source
from .schemas import (
    AppearanceOut,
    DiaryEntryOut,
    LogEntryOut,
    MediaItemOut,
    MediaTypeOut,
    PickOut,
    ServiceLink,
    ServiceSettingOut,
    SourceOut,
)


def media_type_out(m: MediaType) -> MediaTypeOut:
    return MediaTypeOut(
        kind=m.kind,
        label=m.label,
        noun=m.noun,
        noun_plural=m.noun_plural,
        creator_label=m.creator_label,
        verb=m.verb,
        past=m.past,
        gerund=m.gerund,
        noun_verb=m.noun_verb,
        again=m.again,
        services=[
            ServiceLink(
                id=s.id,
                name=s.name,
                url=s.url,
                setting=_setting(s.setting),
                login=s.login_help is not None,
                login_help=s.login_help,
            )
            for s in m.services
        ],
        has_fiction=m.has_fiction,
    )


def _setting(s: ServiceSetting | None) -> ServiceSettingOut | None:
    return ServiceSettingOut(key=s.key, label=s.label, help=s.help, example=s.example) if s else None


def media_types_out() -> list[MediaTypeOut]:
    return [media_type_out(m) for m in MEDIA_TYPES.values()]


def entry_sort_key(e: LogEntry) -> tuple[date, int]:
    # Newest first; entries without a date sort as oldest. Ties break on creation order.
    return (e.consumed_on or date.min, e.id)


def entry_out(entry: LogEntry) -> LogEntryOut:
    return LogEntryOut(
        id=entry.id,
        item_id=entry.item_id,
        consumed_on=entry.consumed_on,
        rating=entry.rating,
        review=entry.review,
        created_at=entry.created_at,
        updated_at=entry.updated_at,
    )


def item_out(item: MediaItem) -> MediaItemOut:
    mt = media_type(item.kind)
    entries = sorted(item.entries, key=entry_sort_key, reverse=True)
    latest = entries[0] if entries else None
    apps = sorted(item.appearances, key=lambda a: (a.rank is None, a.rank or 0, a.source.site_name))
    dated = [e.consumed_on for e in entries if e.consumed_on]
    return MediaItemOut(
        id=item.id,
        kind=item.kind,
        creator=item.creator,
        title=item.title,
        release_year=item.release_year,
        genre=item.genre,
        fiction=item.fiction,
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
        rating=latest.rating if latest else None,
        log_count=len(entries),
        last_consumed_on=max(dated) if dated else None,
        entries=[entry_out(e) for e in entries],
        links=[ServiceLink(**{**link, "setting": _setting(link["setting"])}) for link in mt.links_for(item.creator, item.title)],
        search_text=mt.search_text(item.creator, item.title),
    )


def diary_entry_out(entry: LogEntry) -> DiaryEntryOut:
    return DiaryEntryOut(**entry_out(entry).model_dump(), item=item_out(entry.item))


def pick_out(pick: Pick) -> PickOut:
    return PickOut(
        id=pick.id,
        service=pick.service,
        opened_at=pick.opened_at,
        entry_id=pick.entry_id,
        skipped_at=pick.skipped_at,
        item=item_out(pick.item),
    )


def source_out(source: Source, item_count: int) -> SourceOut:
    out = SourceOut.model_validate(source)
    out.item_count = item_count
    return out
