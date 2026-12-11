import type { MediaItem, MediaType } from "../api/types";
import { formatDate } from "../lib/dates";
import { cap, countLogs } from "../lib/text";
import { RatingBadge } from "./Rating";

/** Your current take on an item — rating and how often you've logged it — in one line. */
export function Take({ item, media, size = "sm", showCount = true }: { item: MediaItem; media: MediaType; size?: "sm" | "md"; showCount?: boolean }) {
  if (item.log_count === 0) return null;
  return (
    <span className="take-line">
      <RatingBadge value={item.rating} size={size} />
      {showCount && (
        <span className="muted small">
          {item.log_count === 1 ? cap(media.past) : countLogs(media, item.log_count)}
          {item.last_consumed_on && ` · ${formatDate(item.last_consumed_on)}`}
        </span>
      )}
    </span>
  );
}
