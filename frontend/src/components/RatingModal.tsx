import { useEffect, useState } from "react";
import type { Pick } from "../api/types";

interface Props {
  pick: Pick;
  onRate: (rating: "up" | "down") => Promise<unknown>;
  onSkip: () => Promise<unknown>;
  onLater: () => void;
}

export function RatingModal({ pick, onRate, onSkip, onLater }: Props) {
  const [busy, setBusy] = useState(false);
  const run = (fn: () => Promise<unknown>) => async () => {
    setBusy(true);
    try {
      await fn();
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onLater();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onLater]);

  return (
    <div className="modal-backdrop" role="presentation" onClick={onLater}>
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="rate-title" onClick={(e) => e.stopPropagation()}>
        <p className="eyebrow">Welcome back</p>
        <h2 id="rate-title">How was it?</h2>
        <p className="modal-album">
          <strong>{pick.album.title}</strong>
          <br />
          {pick.album.artist}
        </p>
        <div className="thumbs">
          <button className="thumb up" disabled={busy} onClick={run(() => onRate("up"))} aria-label="Thumbs up">
            👍
          </button>
          <button className="thumb down" disabled={busy} onClick={run(() => onRate("down"))} aria-label="Thumbs down">
            👎
          </button>
        </div>
        <div className="modal-actions">
          <button className="link-btn" disabled={busy} onClick={onLater}>
            Still listening
          </button>
          <button className="link-btn" disabled={busy} onClick={run(onSkip)}>
            Didn't listen
          </button>
        </div>
      </div>
    </div>
  );
}
