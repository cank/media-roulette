import { useEffect, useState, type FormEvent } from "react";
import { api } from "../api/client";
import type { DiaryEntry, LogEntry, MediaItem, MediaType, Pick } from "../api/types";
import { formatDate, todayISO } from "../lib/dates";
import { cap } from "../lib/text";
import { RatingPicker } from "./Rating";

/** What the dialog is for: answering the "welcome back" prompt, logging from anywhere, or editing. */
export type LogTarget =
  | { mode: "pick"; pick: Pick }
  | { mode: "new"; item: MediaItem }
  | { mode: "edit"; item: MediaItem; entry: LogEntry };

interface Props {
  target: LogTarget;
  media: MediaType; // the words for the item's kind
  onSaved: (entry: DiaryEntry) => void;
  onDeleted?: (entry: LogEntry) => void;
  onClose: () => void;
  /** Pick mode only: "Still listening" (close until next return) and "Didn't listen". */
  onLater?: () => void;
  onSkip?: () => Promise<unknown>;
}

/**
 * The Letterboxd-style "I listened to… / I read…" dialog: date, rating, review.
 * Everything is optional — saving with nothing filled in still records a listen / read.
 */
export function LogModal({ target, media, onSaved, onDeleted, onClose, onLater, onSkip }: Props) {
  const item = target.mode === "pick" ? target.pick.item : target.item;
  const editing = target.mode === "edit" ? target.entry : null;
  const isPick = target.mode === "pick";

  // A new entry starts from your current take (like Letterboxd pre-filling your rating).
  const [rating, setRating] = useState(editing ? editing.rating : item.rating);
  const [review, setReview] = useState(editing?.review ?? "");
  const [dated, setDated] = useState(editing ? editing.consumed_on !== null : true);
  const [date, setDate] = useState(editing?.consumed_on ?? todayISO());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const earlier = item.entries.filter((e) => e.id !== editing?.id);
  const dismiss = isPick ? onLater ?? onClose : onClose;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && dismiss();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [dismiss]);

  const run = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const save = (e: FormEvent) => {
    e.preventDefault();
    const body = { consumed_on: dated && date ? date : null, rating, review };
    run(async () => {
      const saved = editing
        ? await api.updateEntry(editing.id, body)
        : await api.createEntry(item.id, body, isPick ? target.pick.id : null);
      onSaved(saved);
    });
  };

  const remove = () => {
    if (!editing || !confirm("Remove this entry from your diary?")) return;
    run(async () => {
      await api.deleteEntry(editing.id);
      onDeleted?.(editing);
    });
  };

  return (
    <div className="modal-backdrop" role="presentation" onClick={dismiss}>
      <form
        className="modal log-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="log-title"
        onClick={(e) => e.stopPropagation()}
        onSubmit={save}
      >
        <p className="eyebrow">{isPick ? "Welcome back" : editing ? "Edit diary entry" : `Log a ${media.noun_verb}`}</p>
        <h2 id="log-title">{isPick ? "How was it?" : `I ${media.past}…`}</h2>
        <p className="modal-album">
          <strong>{item.title}</strong>
          <br />
          {item.creator}
          {item.release_year !== null && <span className="muted"> · {item.release_year}</span>}
        </p>

        {earlier.length > 0 && (
          <p className="relisten small muted">
            ↻ {editing ? "One of" : `${media.again} —`} {earlier.length} earlier {media.noun_verb}
            {earlier.length === 1 ? "" : "s"}
            {earlier[0]!.consumed_on && `, last on ${formatDate(earlier[0]!.consumed_on)}`}
          </p>
        )}

        <div className="log-row">
          <label className="check">
            <input type="checkbox" checked={dated} onChange={(e) => setDated(e.target.checked)} />
            <span>{cap(media.past)} on</span>
          </label>
          <input
            type="date"
            className="date"
            value={date}
            max={todayISO()}
            disabled={!dated}
            onChange={(e) => setDate(e.target.value)}
            aria-label={`Date ${media.past}`}
          />
        </div>

        <textarea
          value={review}
          onChange={(e) => setReview(e.target.value)}
          placeholder="Add a review…"
          rows={4}
          aria-label="Review"
        />

        <div className="log-row take">
          <RatingPicker value={rating} onChange={setRating} disabled={busy} />
        </div>

        {error && <p className="error small">{error}</p>}

        <div className="modal-actions">
          {editing && (
            <button type="button" className="link-btn danger" disabled={busy} onClick={remove}>
              Delete
            </button>
          )}
          {isPick ? (
            <>
              <button type="button" className="link-btn" disabled={busy} onClick={onLater ?? onClose}>
                Still {media.gerund}
              </button>
              {onSkip && (
                <button type="button" className="link-btn" disabled={busy} onClick={() => run(onSkip)}>
                  Didn't {media.verb}
                </button>
              )}
            </>
          ) : (
            <button type="button" className="link-btn" disabled={busy} onClick={onClose}>
              Cancel
            </button>
          )}
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? "Saving…" : "Save"}
          </button>
        </div>
      </form>
    </div>
  );
}
