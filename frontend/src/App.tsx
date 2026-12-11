import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "./api/client";
import type { DiaryEntry, Kind, LogEntry, MediaItem, MediaType, Source, Stats } from "./api/types";
import { LogModal, type LogTarget } from "./components/LogModal";
import { useReturnPrompt } from "./hooks/useReturnPrompt";
import { loadPrefs, savePrefs, type Prefs } from "./lib/prefs";
import { FALLBACK_TYPE } from "./lib/text";
import { Diary } from "./pages/Diary";
import { Discover } from "./pages/Discover";
import { Import } from "./pages/Import";
import { Library } from "./pages/Library";

type Tab = "discover" | "library" | "diary" | "import";
const TABS: { id: Tab; label: string }[] = [
  { id: "discover", label: "Discover" },
  { id: "library", label: "Library" },
  { id: "diary", label: "Diary" },
  { id: "import", label: "Import" },
];
const KIND_ICONS: Record<string, string> = { album: "💿", book: "📚", movie: "🎬", tv: "📺" };

export default function App() {
  const [tab, setTab] = useState<Tab>("discover");
  const [prefs, setPrefsState] = useState<Prefs>(loadPrefs);
  const [types, setTypes] = useState<MediaType[]>([]);
  const [item, setItem] = useState<MediaItem | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  const [years, setYears] = useState<number[]>([]);
  const [genres, setGenres] = useState<string[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [version, setVersion] = useState(0);
  const [offline, setOffline] = useState(false);
  // The log dialog opened on purpose (Rate / Log / edit). The "welcome back" prompt is separate.
  const [logTarget, setLogTarget] = useState<LogTarget | null>(null);
  const prompt = useReturnPrompt();

  const setPrefs = (p: Prefs) => {
    setPrefsState(p);
    savePrefs(p);
  };

  // The media kind you're looking at (the context switcher). Everything below is per kind.
  const kind: Kind = prefs.kind;
  const media = useMemo(() => types.find((t) => t.kind === kind) ?? types[0] ?? FALLBACK_TYPE, [types, kind]);
  const typeFor = (k: Kind) => types.find((t) => t.kind === k) ?? media;

  useEffect(() => {
    api
      .mediaTypes()
      .then((ts) => {
        setTypes(ts);
        if (ts.length && !ts.some((t) => t.kind === prefs.kind)) setPrefs({ ...prefs, kind: ts[0]!.kind });
      })
      .catch(() => setOffline(true));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const reload = useCallback(async () => {
    try {
      const [s, y, g, st] = await Promise.all([api.sources(kind), api.years(kind), api.genres(kind), api.stats(kind)]);
      setSources(s);
      setYears(y);
      setGenres(g);
      setStats(st);
      setOffline(false);
    } catch {
      setOffline(true);
    }
    setVersion((v) => v + 1);
  }, [kind]);

  useEffect(() => {
    reload();
  }, [reload]);

  // Drop a saved filter that points at a list that no longer exists (or belongs to another kind).
  useEffect(() => {
    if (prefs.sourceId !== null && !sources.some((s) => s.id === prefs.sourceId)) {
      setPrefs({ ...prefs, sourceId: null });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sources]);

  // Same for a genre no item has any more.
  useEffect(() => {
    if (prefs.genre !== null && !genres.includes(prefs.genre)) setPrefs({ ...prefs, genre: null });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [genres]);

  const switchKind = (k: Kind) => {
    if (k === kind) return;
    setPrefs({ ...prefs, kind: k, sourceId: null, year: null, genre: null, fiction: null });
    setItem(null);
    setLogTarget(null);
  };

  const onGo = (a: MediaItem, service: string) => {
    // Fire and forget: the browser is already opening the service in a new tab.
    api.createPick(a.id, service).catch(() => undefined);
  };

  /** After any change to an item's diary: refresh what's on screen. */
  const itemChanged = async (changed: MediaItem | number) => {
    const id = typeof changed === "number" ? changed : changed.id;
    if (item?.id === id) {
      if (typeof changed === "number") setItem(await api.item(id).catch(() => item));
      else setItem(changed);
    }
    reload();
  };

  const onSaved = (entry: DiaryEntry) => {
    if (logTarget === null) prompt.resolved(); // the dialog was the "welcome back" prompt
    else prompt.refresh(); // logging from the Library may have answered the prompt too
    setLogTarget(null);
    itemChanged(entry.item);
  };

  const onDeleted = (entry: LogEntry) => {
    setLogTarget(null);
    itemChanged(entry.item_id);
  };

  const open = (a: MediaItem) => {
    if (a.kind !== kind) setPrefs({ ...prefs, kind: a.kind, sourceId: null, year: null, genre: null, fiction: null });
    setItem(a);
    setTab("discover");
  };

  // A deliberate "Rate"/"Log" click takes precedence over the return prompt.
  const target: LogTarget | null = logTarget ?? (prompt.pending ? { mode: "pick", pick: prompt.pending } : null);
  const targetItem = target ? (target.mode === "pick" ? target.pick.item : target.item) : null;

  return (
    <div className="app">
      <header>
        <h1>
          <span aria-hidden>{KIND_ICONS[kind] ?? "🎲"}</span> Media Roulette
        </h1>
        <nav className="kind-switcher" aria-label="Media type">
          {types.map((t) => (
            <button
              key={t.kind}
              type="button"
              className={t.kind === kind ? "active" : ""}
              aria-pressed={t.kind === kind}
              onClick={() => switchKind(t.kind)}
            >
              <span aria-hidden>{KIND_ICONS[t.kind] ?? "•"}</span> {t.label}
            </button>
          ))}
        </nav>
        <label className="service-pref">
          <span>I {media.verb} on</span>
          <select
            value={prefs.services[kind] ?? media.services[0]?.id ?? ""}
            onChange={(e) => setPrefs({ ...prefs, services: { ...prefs.services, [kind]: e.target.value } })}
          >
            {media.services.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </label>
      </header>

      <nav className="tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t.id} role="tab" aria-selected={tab === t.id} className={tab === t.id ? "active" : ""} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>

      {offline && <p className="error">Can't reach the API. Is the backend running on port 8000?</p>}
      {stats && (
        <p className="stats muted small">
          {stats.items} {stats.items === 1 ? media.noun : media.noun_plural} from {stats.sources} list{stats.sources === 1 ? "" : "s"} ·{" "}
          {stats.logged} {media.past} · {stats.loved} ♥ {stats.liked} 👍 {stats.disliked} 👎
        </p>
      )}

      <main>
        {tab === "discover" && (
          <Discover
            media={media}
            item={item}
            setItem={setItem}
            prefs={prefs}
            setPrefs={setPrefs}
            sources={sources}
            years={years}
            genres={genres}
            onGo={onGo}
            onLog={(a) => setLogTarget({ mode: "new", item: a })}
            onEditEntry={(a, entry) => setLogTarget({ mode: "edit", item: a, entry })}
            goImport={() => setTab("import")}
            totalItems={stats?.items ?? 1}
          />
        )}
        {tab === "library" && (
          <Library media={media} sources={sources} years={years} genres={genres} version={version} onLog={(a) => setLogTarget({ mode: "new", item: a })} onOpen={open} />
        )}
        {tab === "diary" && <Diary media={media} version={version} onEdit={(a, entry) => setLogTarget({ mode: "edit", item: a, entry })} onOpen={open} />}
        {tab === "import" && <Import media={media} sources={sources} onChanged={reload} />}
      </main>

      {target && targetItem && (
        <LogModal
          key={target.mode === "pick" ? `pick-${target.pick.id}` : target.mode === "edit" ? `edit-${target.entry.id}` : `new-${target.item.id}`}
          target={target}
          media={typeFor(targetItem.kind)}
          onSaved={onSaved}
          onDeleted={onDeleted}
          onClose={() => setLogTarget(null)}
          onLater={target.mode === "pick" ? prompt.snooze : undefined}
          onSkip={
            target.mode === "pick"
              ? async () => {
                  await prompt.skip();
                  reload();
                }
              : undefined
          }
        />
      )}
    </div>
  );
}
