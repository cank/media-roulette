import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { Album, RatedFilter, Source } from "../api/types";
import { SourceYearFilters } from "../components/Filters";

interface Props {
  sources: Source[];
  years: number[];
  onOpen: (album: Album) => void;
  version: number; // bump to reload after imports/ratings
}

const PAGE = 50;

export function Library({ sources, years, onOpen, version }: Props) {
  const [q, setQ] = useState("");
  const [rated, setRated] = useState<RatedFilter>("any");
  const [sourceId, setSourceId] = useState<number | null>(null);
  const [year, setYear] = useState<number | null>(null);
  const [items, setItems] = useState<Album[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const load = async (offset: number) => {
    try {
      const page = await api.albums({ q, rated, source_id: sourceId, year, limit: PAGE, offset });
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
  }, [q, rated, sourceId, year, version]);

  const remove = async (a: Album) => {
    if (!confirm(`Remove “${a.title}” by ${a.artist} from your library?`)) return;
    await api.deleteAlbum(a.id);
    setItems((xs) => xs.filter((x) => x.id !== a.id));
    setTotal((t) => t - 1);
  };

  return (
    <section>
      <div className="filters">
        <label className="grow">
          <span>Search</span>
          <input type="search" placeholder="Artist or album" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        <SourceYearFilters sources={sources} years={years} sourceId={sourceId} year={year} onSource={setSourceId} onYear={setYear} />
        <label>
          <span>Rating</span>
          <select value={rated} onChange={(e) => setRated(e.target.value as RatedFilter)}>
            <option value="any">All</option>
            <option value="unrated">Not rated</option>
            <option value="up">👍 Liked</option>
            <option value="down">👎 Disliked</option>
          </select>
        </label>
      </div>

      {error && <p className="error">{error}</p>}
      <p className="muted">
        {total} album{total === 1 ? "" : "s"}
      </p>

      <ul className="library">
        {items.map((a) => (
          <li key={a.id}>
            <div className="lib-main">
              <strong>{a.title}</strong>
              <span>{a.artist}</span>
              <span className="muted small">
                {a.release_year ?? "—"} ·{" "}
                {a.appearances.map((ap) => `${ap.site_name}${ap.rank ? ` #${ap.rank}` : ""}`).join(", ")}
              </span>
            </div>
            <div className="lib-side">
              {(a.thumbs_up > 0 || a.thumbs_down > 0) && (
                <span className="small">
                  {a.last_rating === 1 ? "👍" : "👎"}
                </span>
              )}
              <button className="btn btn-ghost small" onClick={() => onOpen(a)}>
                Listen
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
