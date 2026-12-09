import type { Source } from "../api/types";

interface Props {
  sources: Source[];
  years: number[];
  sourceId: number | null;
  year: number | null;
  onSource: (id: number | null) => void;
  onYear: (y: number | null) => void;
}

export function SourceYearFilters({ sources, years, sourceId, year, onSource, onYear }: Props) {
  return (
    <>
      <label>
        <span>List</span>
        <select value={sourceId ?? ""} onChange={(e) => onSource(e.target.value ? Number(e.target.value) : null)}>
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
        <select value={year ?? ""} onChange={(e) => onYear(e.target.value ? Number(e.target.value) : null)}>
          <option value="">Any year</option>
          {years.map((y) => (
            <option key={y} value={y}>
              {y}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}
