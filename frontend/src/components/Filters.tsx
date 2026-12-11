import type { MediaType, Source } from "../api/types";

export interface ItemFilterValues {
  sourceId: number | null;
  year: number | null;
  genre: string | null;
  fiction: boolean | null;
}

interface Props {
  media: MediaType;
  sources: Source[];
  years: number[];
  genres: string[];
  value: ItemFilterValues;
  onChange: (patch: Partial<ItemFilterValues>) => void;
}

/** List / year / genre / fiction pickers, shared by Discover and the Library. */
export function ItemFilters({ media, sources, years, genres, value, onChange }: Props) {
  return (
    <>
      <label>
        <span>List</span>
        <select value={value.sourceId ?? ""} onChange={(e) => onChange({ sourceId: e.target.value ? Number(e.target.value) : null })}>
          <option value="">All lists</option>
          {sources.map((s) => (
            <option key={s.id} value={s.id}>
              {s.site_name} — {s.list_title}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span>Year</span>
        <select value={value.year ?? ""} onChange={(e) => onChange({ year: e.target.value ? Number(e.target.value) : null })}>
          <option value="">Any year</option>
          {years.map((y) => (
            <option key={y} value={y}>
              {y}
            </option>
          ))}
        </select>
      </label>
      {media.has_fiction && (
        <label>
          <span>Fiction / nonfiction</span>
          <select
            value={value.fiction === null ? "" : String(value.fiction)}
            onChange={(e) => onChange({ fiction: e.target.value === "" ? null : e.target.value === "true" })}
          >
            <option value="">All {media.noun_plural}</option>
            <option value="true">Fiction</option>
            <option value="false">Nonfiction</option>
          </select>
        </label>
      )}
      {genres.length > 0 && (
        <label>
          <span>Genre</span>
          <select value={value.genre ?? ""} onChange={(e) => onChange({ genre: e.target.value || null })}>
            <option value="">Any genre</option>
            {genres.map((g) => (
              <option key={g} value={g}>
                {g}
              </option>
            ))}
          </select>
        </label>
      )}
    </>
  );
}
