import type { Rating } from "../api/types";

export const TIERS: { value: Rating; glyph: string; label: string }[] = [
  { value: "loved", glyph: "♥", label: "Loved" },
  { value: "liked", glyph: "👍", label: "Liked" },
  { value: "disliked", glyph: "👎", label: "Disliked" },
];

export function tierOf(value: Rating) {
  return TIERS.find((t) => t.value === value)!;
}

/** A compact "♥ Loved" badge (read-only). */
export function RatingBadge({ value, size = "sm" }: { value: Rating | null; size?: "sm" | "md" }) {
  if (value === null) return null;
  const t = tierOf(value);
  return (
    <span className={`rating-badge ${value} ${size}`} role="img" aria-label={t.label}>
      <span aria-hidden>{t.glyph}</span> {t.label}
    </span>
  );
}

interface Props {
  value: Rating | null;
  onChange: (value: Rating | null) => void;
  disabled?: boolean;
}

/** The one rating control: three buttons; press the chosen one again to clear it. */
export function RatingPicker({ value, onChange, disabled }: Props) {
  return (
    <div className="rating-picker" role="group" aria-label="Rating">
      {TIERS.map((t) => (
        <button
          key={t.value}
          type="button"
          className={`tier ${t.value} ${value === t.value ? "on" : ""}`}
          aria-pressed={value === t.value}
          disabled={disabled}
          onClick={() => onChange(value === t.value ? null : t.value)}
        >
          <span className="tier-glyph" aria-hidden>
            {t.glyph}
          </span>
          {t.label}
        </button>
      ))}
    </div>
  );
}
