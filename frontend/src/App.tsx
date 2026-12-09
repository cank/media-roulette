import { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import type { Album, ServiceLink, Source, Stats } from "./api/types";
import { RatingModal } from "./components/RatingModal";
import { useReturnPrompt } from "./hooks/useReturnPrompt";
import { loadPrefs, savePrefs, type Prefs } from "./lib/prefs";
import { Discover } from "./pages/Discover";
import { Import } from "./pages/Import";
import { Library } from "./pages/Library";

type Tab = "discover" | "library" | "import";

export default function App() {
  const [tab, setTab] = useState<Tab>("discover");
  const [prefs, setPrefsState] = useState<Prefs>(loadPrefs);
  const [album, setAlbum] = useState<Album | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  const [years, setYears] = useState<number[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [version, setVersion] = useState(0);
  const [offline, setOffline] = useState(false);
  const [services, setServices] = useState<ServiceLink[]>([]);
  const prompt = useReturnPrompt();

  const setPrefs = (p: Prefs) => {
    setPrefsState(p);
    savePrefs(p);
  };

  const reload = useCallback(async () => {
    try {
      const [s, y, st, sv] = await Promise.all([api.sources(), api.years(), api.stats(), api.services()]);
      setServices(sv);
      setSources(s);
      setYears(y);
      setStats(st);
      setOffline(false);
    } catch {
      setOffline(true);
    }
    setVersion((v) => v + 1);
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  // Drop a saved filter that points at a list that no longer exists.
  useEffect(() => {
    if (prefs.sourceId !== null && sources.length && !sources.some((s) => s.id === prefs.sourceId)) {
      setPrefs({ ...prefs, sourceId: null });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sources]);

  const onListen = (a: Album, service: string) => {
    // Fire and forget: the browser is already opening the service in a new tab.
    api.createPick(a.id, service).catch(() => undefined);
  };

  const rate = async (r: "up" | "down") => {
    const done = await prompt.rate(r);
    if (done && album?.id === done.album.id) setAlbum(done.album);
    reload();
  };

  return (
    <div className="app">
      <header>
        <h1>
          <span aria-hidden>💿</span> Media Roulette
        </h1>
        <label className="service-pref">
          <span>I listen on</span>
          <select value={prefs.service} onChange={(e) => setPrefs({ ...prefs, service: e.target.value })}>
            {services.length === 0 && <option value={prefs.service}>{prefs.service}</option>}
            {services.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
      </header>

      <nav className="tabs" role="tablist">
        {(["discover", "library", "import"] as Tab[]).map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} className={tab === t ? "active" : ""} onClick={() => setTab(t)}>
            {t === "discover" ? "Discover" : t === "library" ? "Library" : "Import"}
          </button>
        ))}
      </nav>

      {offline && <p className="error">Can't reach the API. Is the backend running on port 8000?</p>}
      {stats && (
        <p className="stats muted small">
          {stats.albums} albums from {stats.sources} lists · {stats.rated} rated ({stats.thumbs_up} 👍 / {stats.thumbs_down} 👎)
        </p>
      )}

      <main>
        {tab === "discover" && (
          <Discover
            album={album}
            setAlbum={setAlbum}
            prefs={prefs}
            setPrefs={setPrefs}
            sources={sources}
            years={years}
            onListen={onListen}
            goImport={() => setTab("import")}
            totalAlbums={stats?.albums ?? 1}
          />
        )}
        {tab === "library" && (
          <Library
            sources={sources}
            years={years}
            version={version}
            onOpen={(a) => {
              setAlbum(a);
              setTab("discover");
            }}
          />
        )}
        {tab === "import" && <Import sources={sources} onChanged={reload} />}
      </main>

      {prompt.pending && (
        <RatingModal
          pick={prompt.pending}
          onRate={rate}
          onSkip={async () => {
            await prompt.skip();
            reload();
          }}
          onLater={prompt.snooze}
        />
      )}
    </div>
  );
}
