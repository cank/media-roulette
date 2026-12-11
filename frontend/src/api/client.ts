// Typed API client. Uses only fetch, so a future React Native app can import it unchanged:
// call configureApi({ baseUrl: "https://your-server" }) at startup there.
import type {
  DiaryEntry,
  DiaryPage,
  ImportRequest,
  ImportResult,
  ItemPage,
  Kind,
  LogEntryInput,
  MediaItem,
  MediaType,
  ParsePreview,
  Pick,
  SortOrder,
  Source,
  Stats,
  StatusFilter,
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
  mediaTypes: () => request<MediaType[]>("GET", "/api/media-types"),
  stats: (kind?: Kind) => request<Stats>("GET", "/api/stats", { query: { kind } }),

  // items (albums, books, …)
  randomItem: (q: {
    kind: Kind;
    source_id?: number | null;
    year?: number | null;
    genre?: string | null;
    fiction?: boolean | null;
    include_logged?: boolean;
    exclude_id?: number | null;
  }) =>
    request<MediaItem>("GET", "/api/items/random", { query: q }),
  items: (q: {
    kind?: Kind;
    q?: string;
    source_id?: number | null;
    year?: number | null;
    genre?: string | null;
    fiction?: boolean | null;
    status?: StatusFilter;
    sort?: SortOrder;
    limit?: number;
    offset?: number;
  }) => request<ItemPage>("GET", "/api/items", { query: q }),
  item: (id: number) => request<MediaItem>("GET", `/api/items/${id}`),
  updateItem: (
    id: number,
    body: { creator?: string; title?: string; release_year?: number | null; genre?: string | null; fiction?: boolean | null },
  ) =>
    request<MediaItem>("PATCH", `/api/items/${id}`, { body }),
  deleteItem: (id: number) => request<void>("DELETE", `/api/items/${id}`),
  years: (kind?: Kind) => request<number[]>("GET", "/api/items/years", { query: { kind } }),
  genres: (kind?: Kind) => request<string[]>("GET", "/api/items/genres", { query: { kind } }),

  // sources
  sources: (kind?: Kind) => request<Source[]>("GET", "/api/sources", { query: { kind } }),
  previewSource: (url: string, kind: Kind, content?: string) =>
    request<ParsePreview>("POST", "/api/sources/preview", { body: { url, kind, content: content || null } }),
  importSource: (body: ImportRequest) => request<ImportResult>("POST", "/api/sources", { body }),
  deleteSource: (id: number) => request<void>("DELETE", `/api/sources/${id}`),

  // picks
  createPick: (item_id: number, service: string) => request<Pick>("POST", "/api/picks", { body: { item_id, service } }),
  pendingPick: () => request<Pick | null>("GET", "/api/picks/pending"),
  skipPick: (id: number) => request<Pick>("POST", `/api/picks/${id}/skip`),

  // signing in to services (Qobuz): kept on the backend's machine only
  serviceLogin: (service: string) => request<{ connected: boolean }>("GET", `/api/services/${service}/login`),
  serviceSignIn: (service: string, token: string) =>
    request<{ connected: boolean }>("PUT", `/api/services/${service}/login`, { body: { token } }),
  serviceSignOut: (service: string) => request<{ connected: boolean }>("DELETE", `/api/services/${service}/login`),
  directLink: (itemId: number, service: string) => request<{ url: string | null }>("GET", `/api/items/${itemId}/direct/${service}`),
  history: (limit = 50) => request<Pick[]>("GET", "/api/picks", { query: { limit } }),

  // log entries (the diary)
  diary: (q: { kind?: Kind; item_id?: number; limit?: number; offset?: number } = {}) =>
    request<DiaryPage>("GET", "/api/entries", { query: q }),
  createEntry: (item_id: number, body: LogEntryInput, pick_id?: number | null) =>
    request<DiaryEntry>("POST", "/api/entries", { body: { item_id, pick_id: pick_id ?? null, ...body } }),
  updateEntry: (id: number, body: Partial<LogEntryInput>) => request<DiaryEntry>("PATCH", `/api/entries/${id}`, { body }),
  deleteEntry: (id: number) => request<void>("DELETE", `/api/entries/${id}`),
};
