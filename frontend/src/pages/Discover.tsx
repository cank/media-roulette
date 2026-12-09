import { useState } from "react";
import { api } from "../api/client";
import type { Album, Source } from "../api/types";
import { AlbumCard } from "../components/AlbumCard";
import { SourceYearFilters } from "../components/Filters";
import type { Prefs } from "../lib/prefs";

interface Props {
  album: Album | null;
  setAlbum: (a: Album | null) => void;
  prefs: Prefs;
  setPrefs: (p: Prefs) => void;
  sources: Source[];
  years: number[];
  onListen: (album: Album, service: string) => void;
  goImport: () => void;
  totalAlbums: number;
}

export function Discover({ album, setAlbum, prefs, setPrefs, sources, years, onListen, goImport, totalAlbums }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const pull = async () => {
    setLoading(true);
    setError(null);
    try {
      setAlbum(
        await api.randomAlbum({
          source_id: prefs.sourceId,
          year: prefs.year,
          include_rated: prefs.includeRated,
          exclude_id: album?.id,
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  if (totalAlbums === 0) {
    return (
      <section className="empty">
        <h2>No albums yet</h2>
        <p>Import a “best albums of the year” list to get started.</p>
        <button className="btn btn-primary" onClick={goImport}>
          Import a list
        </button>
      </section>
    );
  }

  return (
    <section className="discover">
      <div className="filters">
        <SourceYearFilters
          sources={sources}
          years={years}
          sourceId={prefs.sourceId}
          year={prefs.year}
          onSource={(sourceId) => setPrefs({ ...prefs, sourceId })}
          onYear={(year) => setPrefs({ ...prefs, year })}
        />
        <label className="check">
          <input
            type="checkbox"
            checked={prefs.includeRated}
            onChange={(e) => setPrefs({ ...prefs, includeRated: e.target.checked })}
          />
          <span>Include albums I've rated</span>
        </label>
      </div>

      <button className="btn btn-primary btn-big" onClick={pull} disabled={loading}>
        {loading ? "Shuffling…" : album ? "🎲 Pull another" : "🎲 Pull a random album"}
      </button>

      {error && <p className="error">{error}</p>}
      {album && <AlbumCard album={album} preferredService={prefs.service} onListen={(s) => onListen(album, s)} />}
    </section>
  );
}
