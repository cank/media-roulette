// Small per-device preferences. Wrapped so a mobile app can swap in AsyncStorage.
const KEY = "mediaRoulette.prefs";

export interface Prefs {
  service: string; // preferred music service id
  includeRated: boolean;
  sourceId: number | null;
  year: number | null;
}

const DEFAULTS: Prefs = { service: "spotify", includeRated: false, sourceId: null, year: null };

export function loadPrefs(): Prefs {
  try {
    return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) ?? "{}") };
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
