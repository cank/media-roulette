// Mirrors backend/app/schemas.py.

/** A media kind: "album", "book", … — see GET /api/media-types. */
export type Kind = string;

/** Something a service's links need from the user, e.g. which library they use Libby with. */
export interface ServiceSetting {
  key: string; // the {key} placeholder in the link's url
  label: string;
  help: string;
  example: string; // placeholder: "lapl"
}

export interface ServiceLink {
  id: string;
  name: string;
  url: string;
  setting: ServiceSetting | null; // see lib/services.ts
  login: boolean; // signing in lets the app open items directly (Qobuz)
  login_help?: string | null; // how to get the token (media types only)
}

/** Everything the UI needs to present one kind of media (words + services). */
export interface MediaType {
  kind: Kind;
  label: string; // "Music"
  noun: string; // "album"
  noun_plural: string; // "albums"
  creator_label: string; // "Artist"
  verb: string; // "listen"
  past: string; // "listened"
  gerund: string; // "listening"
  noun_verb: string; // "listen" (a listen, 2 listens)
  again: string; // "Relisten"
  services: ServiceLink[]; // url is a template
  has_fiction: boolean; // items are fiction or nonfiction (books)
}

export interface Appearance {
  source_id: number;
  site_name: string;
  list_title: string;
  url: string;
  rank: number | null;
}

/** The one rating scale. */
export type Rating = "loved" | "liked" | "disliked";

/** One listen / read, Letterboxd-diary style. */
export interface LogEntry {
  id: number;
  item_id: number;
  consumed_on: string | null; // YYYY-MM-DD
  rating: Rating | null;
  review: string;
  created_at: string;
  updated_at: string;
}

export interface MediaItem {
  id: number;
  kind: Kind;
  creator: string; // artist, author, …
  title: string;
  release_year: number | null;
  genre: string | null; // "Literary fiction", "Hip-hop"
  fiction: boolean | null; // books only; null = unknown
  appearances: Appearance[];
  /** Your current take = the latest entry's rating. */
  rating: Rating | null;
  log_count: number;
  last_consumed_on: string | null;
  entries: LogEntry[]; // newest first
  links: ServiceLink[];
  search_text: string;
}

export interface ItemPage {
  items: MediaItem[];
  total: number;
}

export interface DiaryEntry extends LogEntry {
  item: MediaItem;
}

export interface DiaryPage {
  items: DiaryEntry[];
  total: number;
}

export interface LogEntryInput {
  consumed_on: string | null;
  rating: Rating | null;
  review: string;
}

export interface Source {
  id: number;
  kind: Kind;
  url: string;
  site_name: string;
  list_title: string;
  list_year: number | null;
  genre: string | null; // what the whole list covers
  fiction: boolean | null;
  imported_at: string;
  item_count: number;
}

export interface Entry {
  creator: string;
  title: string;
  release_year: number | null;
  rank: number | null;
  genre?: string | null;
  fiction?: boolean | null;
}

export interface ParsePreview {
  url: string;
  kind: Kind;
  site_name: string;
  list_title: string;
  list_year: number | null;
  list_genre: string | null; // from the list's title; applies to entries without their own
  list_fiction: boolean | null;
  strategy: string;
  entries: Entry[];
  warnings: string[];
}

export interface ImportRequest {
  url: string;
  kind: Kind;
  site_name?: string | null;
  list_title: string;
  list_year: number | null;
  list_genre?: string | null;
  list_fiction?: boolean | null;
  entries: Entry[];
}

export interface ImportResult {
  source: Source;
  items_created: number;
  items_matched: number;
}

export interface Pick {
  id: number;
  service: string | null;
  opened_at: string;
  entry_id: number | null;
  skipped_at: string | null;
  item: MediaItem;
}

export interface Stats {
  kind: Kind | null;
  items: number;
  sources: number;
  logged: number;
  entries: number;
  loved: number;
  liked: number;
  disliked: number;
}

export type StatusFilter = "any" | "unlogged" | "logged" | "loved" | "liked" | "disliked" | "unrated";
export type SortOrder = "creator" | "rating" | "recent";
