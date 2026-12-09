import { useState } from "react";
import type { Album, ServiceLink } from "../api/types";
import { copyText } from "../lib/clipboard";

interface Props {
  album: Album;
  preferredService: string;
  /** Called when the user heads off to listen (opened a service or copied the name). */
  onListen: (service: string) => void;
}

export function AlbumCard({ album, preferredService, onListen }: Props) {
  const [copied, setCopied] = useState(false);
  const preferred = album.links.find((l) => l.id === preferredService) ?? album.links[0];
  const others = album.links.filter((l) => l.id !== preferred.id);

  const copy = async () => {
    if (await copyText(album.search_text)) {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
      onListen("copy");
    }
  };

  return (
    <article className="album-card">
      <div className="album-art" aria-hidden>
        <span>{initials(album.artist)}</span>
      </div>
      <div className="album-body">
        <h2 className="album-title">{album.title}</h2>
        <p className="album-artist">{album.artist}</p>
        <p className="album-meta">
          {album.release_year ?? "Year unknown"}
          {album.last_rating !== null && (
            <span className="badge">{album.last_rating === 1 ? "👍 you liked this" : "👎 not for you"}</span>
          )}
        </p>

        <ul className="appearances">
          {album.appearances.map((a) => (
            <li key={a.source_id}>
              {a.rank !== null && <strong>#{a.rank}</strong>}{" "}
              <a href={a.url} target="_blank" rel="noreferrer">
                {a.site_name}
              </a>{" "}
              <span className="muted">— {a.list_title}</span>
            </li>
          ))}
        </ul>

        <div className="listen">
          <ServiceButton link={preferred} primary onClick={() => onListen(preferred.id)} />
          <details className="more-services">
            <summary>Other services</summary>
            <div className="service-grid">
              {others.map((l) => (
                <ServiceButton key={l.id} link={l} onClick={() => onListen(l.id)} />
              ))}
            </div>
          </details>
        </div>

        <div className="copy-row">
          <input readOnly value={album.search_text} onFocus={(e) => e.currentTarget.select()} aria-label="Album name" />
          <button type="button" onClick={copy}>
            {copied ? "Copied ✓" : "Copy"}
          </button>
        </div>
        <p className="hint">Not on your service? Copy the name and search for it wherever you listen.</p>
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
