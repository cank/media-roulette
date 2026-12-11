import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { MediaItem, MediaType, SortOrder, Source, StatusFilter } from "../api/types";
import { ItemFilters, type ItemFilterValues } from "../components/Filters";
import { Take } from "../components/Take";
import { cap, genreLine } from "../lib/text";

interface Props {
  media: MediaType;
  sources: Source[];
  years: number[];
  genres: string[];
  onOpen: (item: MediaItem) => void;
  onLog: (item: MediaItem) => void;
  version: number; // bump to reload after imports/ratings
}

const PAGE = 50;
const NO_FILTERS: ItemFilterValues = { sourceId: null, year: null, genre: null, fiction: null };

export function Library({ media, sources, years, genres, onOpen, onLog, version }: Props) {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<StatusFilter>("any");
  const [sort, setSort] = useState<SortOrder>("creator");
  const [filters, setFilters] = useState<ItemFilterValues>(NO_FILTERS);
  const [items, setItems] = useState<MediaItem[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const load = async (offset: number) => {
    try {
      const page = await api.items({
        kind: media.kind,
        q,
        status,
        sort,
        source_id: filters.sourceId,
        year: filters.year,
        genre: filters.genre,
        fiction: filters.fiction,
        limit: PAGE,
        offset,
      });
      setItems((prev) => (offset === 0 ? page.items : [...prev, ...page.items]));
      setTotal(page.total);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  useEffect(() => {
    const t = setTimeout(() => load(0), 200);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [media.kind, q, status, sort, filters, version]);

  // Filters that belong to another kind's lists don't carry over.
  useEffect(() => setFilters(NO_FILTERS), [media.kind]);

  const remove = async (a: MediaItem) => {
    if (!confirm(`Remove “${a.title}” by ${a.creator} from your library?`)) return;
    await api.deleteItem(a.id);
    setItems((xs) => xs.filter((x) => x.id !== a.id));
    setTotal((t) => t - 1);
  };

  return (
    <section>
      <div className="filters">
        <label className="grow">
          <span>Search</span>
          <input type="search" placeholder={`${media.creator_label} or title`} value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        <ItemFilters
          media={media}
          sources={sources}
          years={years}
          genres={genres}
          value={filters}
          onChange={(patch) => setFilters((f) => ({ ...f, ...patch }))}
        />
        <label>
          <span>Status</span>
          <select value={status} onChange={(e) => setStatus(e.target.value as StatusFilter)}>
            <option value="any">All</option>
            <option value="unlogged">Not {media.past} yet</option>
            <option value="logged">{cap(media.past)}</option>
            <option value="loved">♥ Loved</option>
            <option value="liked">👍 Liked</option>
            <option value="disliked">👎 Disliked</option>
            <option value="unrated">{cap(media.past)}, not rated</option>
          </select>
        </label>
        <label>
          <span>Sort by</span>
          <select value={sort} onChange={(e) => setSort(e.target.value as SortOrder)}>
            <option value="creator">{media.creator_label}</option>
            <option value="rating">Highest rated</option>
            <option value="recent">Recently {media.past}</option>
          </select>
        </label>
      </div>

      {error && <p className="error">{error}</p>}
      <p className="muted">
        {total} {total === 1 ? media.noun : media.noun_plural}
      </p>

      <ul className="library">
        {items.map((a) => (
          <li key={a.id}>
            <div className="lib-main">
              <strong>{a.title}</strong>
              <span>{a.creator}</span>
              <span className="muted small">
                {a.release_year ?? "—"}
                {genreLine(a) && ` · ${genreLine(a)}`} ·{" "}
                {a.appearances.map((ap) => `${ap.site_name}${ap.rank ? ` #${ap.rank}` : ""}`).join(", ")}
              </span>
              <Take item={a} media={media} />
            </div>
            <div className="lib-side">
              <button className="btn btn-ghost small" onClick={() => onLog(a)} aria-label={`Rate or log ${a.title}`} title={`Rate, review, log a ${media.noun_verb}`}>
                {a.log_count ? "✎ Log" : "Rate"}
              </button>
              <button className="btn btn-ghost small" onClick={() => onOpen(a)}>
                {cap(media.verb)}
              </button>
              <button className="link-btn small" onClick={() => remove(a)} aria-label={`Remove ${a.title}`}>
                ✕
              </button>
            </div>
          </li>
        ))}
      </ul>
      {items.length < total && (
        <button className="btn btn-ghost" onClick={() => load(items.length)}>
          Load more
        </button>
      )}
    </section>
  );
}
