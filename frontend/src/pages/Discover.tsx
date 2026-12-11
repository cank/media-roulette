import { useState } from "react";
import { api } from "../api/client";
import type { LogEntry, MediaItem, MediaType, Source } from "../api/types";
import { ItemFilters } from "../components/Filters";
import { ItemCard } from "../components/ItemCard";
import type { Prefs } from "../lib/prefs";
import type { ServiceAccess } from "../lib/services";

interface Props {
  media: MediaType;
  item: MediaItem | null;
  setItem: (a: MediaItem | null) => void;
  prefs: Prefs;
  setPrefs: (p: Prefs) => void;
  sources: Source[];
  years: number[];
  genres: string[];
  services: ServiceAccess;
  onGo: (item: MediaItem, service: string) => void;
  onLog: (item: MediaItem) => void;
  onEditEntry: (item: MediaItem, entry: LogEntry) => void;
  goImport: () => void;
  totalItems: number;
}

export function Discover({ media, item, setItem, prefs, setPrefs, sources, years, genres, services, onGo, onLog, onEditEntry, goImport, totalItems }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const pull = async () => {
    setLoading(true);
    setError(null);
    try {
      setItem(
        await api.randomItem({
          kind: media.kind,
          source_id: prefs.sourceId,
          year: prefs.year,
          genre: prefs.genre,
          fiction: media.has_fiction ? prefs.fiction : null,
          include_logged: prefs.includeLogged,
          exclude_id: item?.id,
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  if (totalItems === 0) {
    return (
      <section className="empty">
        <h2>No {media.noun_plural} yet</h2>
        <p>Import a “best {media.noun_plural} of the year” list to get started.</p>
        <button className="btn btn-primary" onClick={goImport}>
          Import a list
        </button>
      </section>
    );
  }

  return (
    <section className="discover">
      <div className="filters">
        <ItemFilters
          media={media}
          sources={sources}
          years={years}
          genres={genres}
          value={prefs}
          onChange={(patch) => setPrefs({ ...prefs, ...patch })}
        />
        <label className="check">
          <input type="checkbox" checked={prefs.includeLogged} onChange={(e) => setPrefs({ ...prefs, includeLogged: e.target.checked })} />
          <span>Include {media.noun_plural} I've already logged</span>
        </label>
      </div>

      <button className="btn btn-primary btn-big" onClick={pull} disabled={loading}>
        {loading ? "Shuffling…" : item ? "🎲 Pull another" : `🎲 Pull a random ${media.noun}`}
      </button>

      {error && <p className="error">{error}</p>}
      {item && (
        <ItemCard
          item={item}
          media={media}
          preferredService={prefs.services[media.kind]}
          services={services}
          onGo={(s) => onGo(item, s)}
          onLog={() => onLog(item)}
          onEditEntry={(e) => onEditEntry(item, e)}
        />
      )}
    </section>
  );
}
