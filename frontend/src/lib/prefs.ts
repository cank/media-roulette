// Small per-device preferences. Wrapped so a mobile app can swap in AsyncStorage.
import type { Kind } from "../api/types";

const KEY = "mediaRoulette.prefs";

export interface Prefs {
  kind: Kind; // which media you're looking at: "album", "book", …
  services: Record<Kind, string>; // preferred service per kind, e.g. { album: "spotify", book: "goodreads" }
  includeLogged: boolean; // offer items already in the diary when pulling at random
  sourceId: number | null;
  year: number | null;
  genre: string | null;
  fiction: boolean | null; // books: true = fiction only, false = nonfiction only
}

const DEFAULTS: Prefs = { kind: "album", services: {}, includeLogged: false, sourceId: null, year: null, genre: null, fiction: null };

export function loadPrefs(): Prefs {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    return { ...DEFAULTS, ...saved, services: { ...(saved.services ?? {}) } };
  } catch {
    return DEFAULTS;
  }
}

export function savePrefs(p: Prefs) {
  try {
    localStorage.setItem(KEY, JSON.stringify(p));
  } catch {
    /* private mode etc. — preferences just won't persist */
  }
}
