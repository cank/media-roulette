// Mirrors backend/app/schemas.py.

export interface Appearance {
  source_id: number;
  site_name: string;
  list_title: string;
  url: string;
  rank: number | null;
}

export interface ServiceLink {
  id: string;
  name: string;
  url: string;
}

export interface Album {
  id: number;
  artist: string;
  title: string;
  release_year: number | null;
  appearances: Appearance[];
  thumbs_up: number;
  thumbs_down: number;
  last_rating: 1 | -1 | null;
  links: ServiceLink[];
  search_text: string;
}

export interface AlbumPage {
  items: Album[];
  total: number;
}

export interface Source {
  id: number;
  url: string;
  site_name: string;
  list_title: string;
  list_year: number | null;
  imported_at: string;
  album_count: number;
}

export interface Entry {
  artist: string;
  title: string;
  release_year: number | null;
  rank: number | null;
}

export interface ParsePreview {
  url: string;
  site_name: string;
  list_title: string;
  list_year: number | null;
  strategy: string;
  entries: Entry[];
  warnings: string[];
}

export interface ImportRequest {
  url: string;
  site_name?: string | null;
  list_title: string;
  list_year: number | null;
  entries: Entry[];
}

export interface ImportResult {
  source: Source;
  albums_created: number;
  albums_matched: number;
}

export interface Pick {
  id: number;
  service: string | null;
  opened_at: string;
  rating: 1 | -1 | null;
  rated_at: string | null;
  skipped_at: string | null;
  album: Album;
}

export interface Stats {
  albums: number;
  sources: number;
  rated: number;
  thumbs_up: number;
  thumbs_down: number;
}

export type RatedFilter = "any" | "unrated" | "up" | "down";
