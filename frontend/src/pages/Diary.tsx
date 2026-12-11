import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { DiaryEntry, LogEntry, MediaItem, MediaType } from "../api/types";
import { RatingBadge } from "../components/Rating";
import { formatMonth, parseISODate } from "../lib/dates";

interface Props {
  media: MediaType;
  version: number; // bump to reload after logging
  onEdit: (item: MediaItem, entry: LogEntry) => void;
  onOpen: (item: MediaItem) => void;
}

const PAGE = 50;

/** Everything you've logged, newest first, grouped by month — like the Letterboxd diary. */
export function Diary({ media, version, onEdit, onOpen }: Props) {
  const [items, setItems] = useState<DiaryEntry[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);

  const load = async (offset: number) => {
    try {
      const page = await api.diary({ kind: media.kind, limit: PAGE, offset });
      setItems((prev) => (offset === 0 ? page.items : [...prev, ...page.items]));
      setTotal(page.total);
      setError(null);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  useEffect(() => {
    load(0);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version, media.kind]);

  if (error) return <p className="error">{error}</p>;
  if (total === 0) {
    return (
      <section className="empty">
        <h2>Your {media.label.toLowerCase()} diary is empty</h2>
        <p>
          Log a {media.noun} from Discover or the Library — the date you {media.past} it, loved / liked / disliked, and a review — and it shows up
          here.
        </p>
      </section>
    );
  }

  const groups = groupByMonth(items);

  return (
    <section className="diary">
      <p className="muted">
        {total} entr{total === 1 ? "y" : "ies"}
      </p>
      {groups.map((g) => (
        <div key={g.key} className="diary-month">
          <h3>{g.label}</h3>
          <ul>
            {g.entries.map((e) => {
              const again = e.item.entries.some((o) => o.id !== e.id && isEarlier(o, e));
              return (
                <li key={e.id} className="diary-entry">
                  <div className="diary-day" aria-label={e.consumed_on ?? "No date"}>
                    {e.consumed_on ? parseISODate(e.consumed_on).getDate() : "—"}
                  </div>
                  <div className="diary-main">
                    <div className="diary-title">
                      <button type="button" className="link-btn title-btn" onClick={() => onOpen(e.item)}>
                        {e.item.title}
                      </button>{" "}
                      <span className="muted">
                        {e.item.creator}
                        {e.item.release_year !== null && ` · ${e.item.release_year}`}
                      </span>
                    </div>
                    <div className="entry-head">
                      <RatingBadge value={e.rating} />
                      {again && (
                        <span className="muted small" title={`You'd ${media.past} this before`}>
                          ↻ {media.again.toLowerCase()}
                        </span>
                      )}
                      <button type="button" className="link-btn small" onClick={() => onEdit(e.item, e)}>
                        edit
                      </button>
                    </div>
                    {e.review && <p className="review">{e.review}</p>}
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
      {items.length < total && (
        <button className="btn btn-ghost" onClick={() => load(items.length)}>
          Load more
        </button>
      )}
    </section>
  );
}

function isEarlier(other: LogEntry, entry: LogEntry): boolean {
  if (other.consumed_on && entry.consumed_on) {
    return other.consumed_on < entry.consumed_on || (other.consumed_on === entry.consumed_on && other.id < entry.id);
  }
  if (other.consumed_on && !entry.consumed_on) return true; // dated entries come before undated ones
  if (!other.consumed_on && !entry.consumed_on) return other.id < entry.id;
  return false;
}

function groupByMonth(entries: DiaryEntry[]) {
  const groups: { key: string; label: string; entries: DiaryEntry[] }[] = [];
  for (const e of entries) {
    const key = e.consumed_on ? e.consumed_on.slice(0, 7) : "undated";
    let g = groups[groups.length - 1];
    if (!g || g.key !== key) {
      g = { key, label: e.consumed_on ? formatMonth(e.consumed_on) : "No date", entries: [] };
      groups.push(g);
    }
    g.entries.push(e);
  }
  return groups;
}
