import { useState } from "react";
import type { LogEntry, MediaItem, MediaType, ServiceLink } from "../api/types";
import { copyText } from "../lib/clipboard";
import { formatDate } from "../lib/dates";
import { genreLine } from "../lib/text";
import { RatingBadge } from "./Rating";
import { Take } from "./Take";

interface Props {
  item: MediaItem;
  media: MediaType;
  preferredService: string | undefined;
  /** Called when the user heads off to listen / read (opened a service or copied the name). */
  onGo: (service: string) => void;
  /** Open the log dialog: rate / review / record a listen or read. */
  onLog: () => void;
  onEditEntry: (entry: LogEntry) => void;
}

export function ItemCard({ item, media, preferredService, onGo, onLog, onEditEntry }: Props) {
  const [copied, setCopied] = useState(false);
  const preferred = item.links.find((l) => l.id === preferredService) ?? item.links[0];
  const others = item.links.filter((l) => l.id !== preferred?.id);

  const copy = async () => {
    if (await copyText(item.search_text)) {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
      onGo("copy");
    }
  };

  return (
    <article className="item-card">
      <div className={`item-art kind-${item.kind}`} aria-hidden>
        <span>{initials(item.creator)}</span>
      </div>
      <div className="item-body">
        <h2 className="item-title">{item.title}</h2>
        <p className="item-creator">{item.creator}</p>
        <p className="item-meta">
          {item.release_year ?? "Year unknown"}
          {genreLine(item) && <span>· {genreLine(item)}</span>}
          <Take item={item} media={media} size="md" />
        </p>

        <ul className="appearances">
          {item.appearances.map((a) => (
            <li key={a.source_id}>
              {a.rank !== null && <strong>#{a.rank}</strong>}{" "}
              <a href={a.url} target="_blank" rel="noreferrer">
                {a.site_name}
              </a>{" "}
              <span className="muted">— {a.list_title}</span>
            </li>
          ))}
        </ul>

        {preferred && (
          <div className="go">
            <ServiceButton link={preferred} primary onClick={() => onGo(preferred.id)} />
            {others.length > 0 && (
              <details className="more-services">
                <summary>Other services</summary>
                <div className="service-grid">
                  {others.map((l) => (
                    <ServiceButton key={l.id} link={l} onClick={() => onGo(l.id)} />
                  ))}
                </div>
              </details>
            )}
          </div>
        )}

        <div className="copy-row">
          <input readOnly value={item.search_text} onFocus={(e) => e.currentTarget.select()} aria-label={`${media.noun} name`} />
          <button type="button" onClick={copy}>
            {copied ? "Copied ✓" : "Copy"}
          </button>
        </div>
        <p className="hint">Not on your service? Copy the name and search for it wherever you {media.verb}.</p>

        <div className="log-section">
          <button type="button" className="btn btn-ghost" onClick={onLog}>
            {item.log_count ? `✎ Log another ${media.noun_verb}` : "✎ Rate, review or log"}
          </button>
          {item.entries.length > 0 && (
            <ul className="entry-list">
              {item.entries.map((e) => (
                <li key={e.id}>
                  <div className="entry-head">
                    <span className="muted small">{e.consumed_on ? formatDate(e.consumed_on) : "No date"}</span>
                    <RatingBadge value={e.rating} />
                    <button type="button" className="link-btn small" onClick={() => onEditEntry(e)}>
                      edit
                    </button>
                  </div>
                  {e.review && <p className="review">{e.review}</p>}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </article>
  );
}

function ServiceButton({ link, primary, onClick }: { link: ServiceLink; primary?: boolean; onClick: () => void }) {
  // A real link (not window.open) so popup blockers and mobile universal links behave.
  return (
    <a className={`btn ${primary ? "btn-primary" : "btn-ghost"}`} href={link.url} target="_blank" rel="noreferrer" onClick={onClick}>
      {primary ? `Open in ${link.name}` : link.name}
    </a>
  );
}

function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join("");
}
