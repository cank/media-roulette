import type { MediaType } from "../api/types";

export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** "2 listens" / "1 read" — the noun form of a media type's verb. */
export function countLogs(m: MediaType, n: number): string {
  return n === 1 ? `1 ${m.noun_verb}` : `${n} ${m.noun_verb}s`;
}

/** "Fiction" / "Nonfiction", or null when unknown. */
export const fictionLabel = (f: boolean | null | undefined) => (f == null ? null : f ? "Fiction" : "Nonfiction");

/** A genre and fiction/nonfiction for display: "Memoir · Nonfiction". Empty when neither is known. */
export function genreLine(item: { genre?: string | null; fiction?: boolean | null }): string {
  return [item.genre, fictionLabel(item.fiction)].filter(Boolean).join(" · ");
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
  has_fiction: false,
};
