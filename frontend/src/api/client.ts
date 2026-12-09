// Typed API client. Uses only fetch, so a future React Native app can import it unchanged:
// call configureApi({ baseUrl: "https://your-server" }) at startup there.
import type {
  Album,
  AlbumPage,
  ImportRequest,
  ImportResult,
  ParsePreview,
  Pick,
  RatedFilter,
  ServiceLink,
  Source,
  Stats,
} from "./types";

let baseUrl = (import.meta.env?.VITE_API_URL as string | undefined) ?? "";

export function configureApi(opts: { baseUrl: string }) {
  baseUrl = opts.baseUrl.replace(/\/$/, "");
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type Query = Record<string, string | number | boolean | null | undefined>;

async function request<T>(method: string, path: string, opts: { body?: unknown; query?: Query } = {}): Promise<T> {
  const qs = Object.entries(opts.query ?? {})
    .filter(([, v]) => v !== undefined && v !== null && v !== "")
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
    .join("&");
  const res = await fetch(`${baseUrl}${path}${qs ? `?${qs}` : ""}`, {
    method,
    headers: opts.body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    const msg =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? detail.map((d: { loc?: unknown[]; msg: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`).join("; ")
          : `Request failed (${res.status})`;
    throw new ApiError(res.status, msg);
  }
  return data as T;
}

export const api = {
  stats: () => request<Stats>("GET", "/api/stats"),
  services: () => request<ServiceLink[]>("GET", "/api/services"),

  // albums
  randomAlbum: (q: { source_id?: number | null; year?: number | null; include_rated?: boolean; exclude_id?: number | null }) =>
    request<Album>("GET", "/api/albums/random", { query: q }),
  albums: (q: { q?: string; source_id?: number | null; year?: number | null; rated?: RatedFilter; limit?: number; offset?: number }) =>
    request<AlbumPage>("GET", "/api/albums", { query: q }),
  album: (id: number) => request<Album>("GET", `/api/albums/${id}`),
  updateAlbum: (id: number, body: { artist?: string; title?: string; release_year?: number | null }) =>
    request<Album>("PATCH", `/api/albums/${id}`, { body }),
  deleteAlbum: (id: number) => request<void>("DELETE", `/api/albums/${id}`),
  years: () => request<number[]>("GET", "/api/albums/years"),

  // sources
  sources: () => request<Source[]>("GET", "/api/sources"),
  previewSource: (url: string, content?: string) =>
    request<ParsePreview>("POST", "/api/sources/preview", { body: { url, content: content || null } }),
  importSource: (body: ImportRequest) => request<ImportResult>("POST", "/api/sources", { body }),
  deleteSource: (id: number) => request<void>("DELETE", `/api/sources/${id}`),

  // picks
  createPick: (album_id: number, service: string) => request<Pick>("POST", "/api/picks", { body: { album_id, service } }),
  pendingPick: () => request<Pick | null>("GET", "/api/picks/pending"),
  ratePick: (id: number, rating: "up" | "down") => request<Pick>("POST", `/api/picks/${id}/rating`, { body: { rating } }),
  skipPick: (id: number) => request<Pick>("POST", `/api/picks/${id}/skip`),
  history: (limit = 50) => request<Pick[]>("GET", "/api/picks", { query: { limit } }),
};
