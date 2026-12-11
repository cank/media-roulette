import type { MediaType } from "../api/types";

export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** "2 listens" / "1 read" — the noun form of a media type's verb. */
export function countLogs(m: MediaType, n: number): string {
  return n === 1 ? `1 ${m.noun_verb}` : `${n} ${m.noun_verb}s`;
}

/** A placeholder media type so components can render before /api/media-types has answered. */
export const FALLBACK_TYPE: MediaType = {
  kind: "album",
  label: "Music",
  noun: "album",
  noun_plural: "albums",
  creator_label: "Artist",
  verb: "listen",
  past: "listened",
  gerund: "listening",
  noun_verb: "listen",
  again: "Relisten",
  services: [],
};
