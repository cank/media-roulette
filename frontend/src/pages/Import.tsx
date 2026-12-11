import { useState } from "react";
import { api } from "../api/client";
import type { Entry, ImportResult, MediaType, ParsePreview, Source } from "../api/types";
import { cap, fictionLabel } from "../lib/text";

interface Props {
  media: MediaType;
  sources: Source[];
  onChanged: () => void;
}

export function Import({ media, sources, onChanged }: Props) {
  const [url, setUrl] = useState("");
  const [paste, setPaste] = useState("");
  // The page's own markup, when the paste (or an uploaded saved page) has it. Plain text loses
  // the headings and list structure the parser relies on, so this is sent instead when present.
  const [pasteHtml, setPasteHtml] = useState<string | null>(null);
  const [showPaste, setShowPaste] = useState(false);
  const [preview, setPreview] = useState<ParsePreview | null>(null);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ImportResult | null>(null);

  const find = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const p = await api.previewSource(url.trim(), media.kind, showPaste ? (pasteHtml ?? paste) : undefined);
      setPreview(p);
      setEntries(p.entries);
      if (!p.entries.length && !showPaste) setShowPaste(true);
    } catch (err) {
      setError((err as Error).message);
      setShowPaste(true);
    } finally {
      setBusy(false);
    }
  };

  const save = async () => {
    if (!preview) return;
    const clean = entries.filter((x) => x.creator.trim() && x.title.trim());
    setBusy(true);
    setError(null);
    try {
      const r = await api.importSource({
        url: preview.url,
        kind: media.kind,
        site_name: preview.site_name,
        list_title: preview.list_title,
        list_year: preview.list_year,
        list_genre: preview.list_genre,
        list_fiction: media.has_fiction ? preview.list_fiction : null,
        entries: clean,
      });
      setResult(r);
      setPreview(null);
      setEntries([]);
      setUrl("");
      setPaste("");
      setPasteHtml(null);
      setShowPaste(false);
      onChanged();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const onPaste = (e: React.ClipboardEvent<HTMLTextAreaElement>) => {
    const html = e.clipboardData.getData("text/html");
    if (!html) return; // plain text: let the textarea handle it
    e.preventDefault();
    setPaste(e.clipboardData.getData("text/plain"));
    setPasteHtml(html);
  };

  const onFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // allow choosing the same file again
    if (!file) return;
    const html = await file.text();
    setPasteHtml(html);
    setPaste(new DOMParser().parseFromString(html, "text/html").body.innerText.trim());
  };

  const edit = (i: number, patch: Partial<Entry>) => setEntries((xs) => xs.map((x, j) => (j === i ? { ...x, ...patch } : x)));
  const num = (v: string) => (v.trim() === "" ? null : Number(v));

  const removeSource = async (s: Source) => {
    if (!confirm(`Remove “${s.list_title}”? ${cap(media.noun_plural)} that are only on this list (and you haven't logged) are removed too.`)) return;
    await api.deleteSource(s.id);
    onChanged();
  };

  return (
    <section className="import">
      <form onSubmit={find} className="card">
        <h2>Import a {media.label.toLowerCase()} list</h2>
        <p className="muted">Paste the link to a page like “The 50 Best {cap(media.noun_plural)} of 2025”.</p>
        <div className="row">
          <input
            type="url"
            required
            placeholder="https://…"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="grow"
          />
          <button className="btn btn-primary" disabled={busy}>
            {busy && !preview ? "Reading…" : `Find ${media.noun_plural}`}
          </button>
        </div>
        <button type="button" className="link-btn small" onClick={() => setShowPaste((s) => !s)}>
          {showPaste ? "Hide pasted text" : "Site blocked or list missing? Paste the page text instead"}
        </button>
        {showPaste && (
          <>
            <textarea
              rows={8}
              placeholder={`Select the list on the page in your browser, copy, and paste here.\n\n1. ${media.creator_label} – ${cap(media.noun)}\n2. ${media.creator_label} – ${cap(media.noun)}\n…`}
              value={paste}
              onPaste={onPaste}
              onChange={(e) => {
                setPaste(e.target.value);
                setPasteHtml(null); // hand edits win over the copied formatting
              }}
            />
            <p className="muted small">
              {pasteHtml ? "Using the page's formatting. " : ""}
              Or{" "}
              <label className="link-btn small">
                upload a saved page
                <input type="file" accept=".html,.htm,text/html" hidden onChange={onFile} />
              </label>{" "}
              (in your browser: File → Save Page As…).
            </p>
          </>
        )}
      </form>

      {error && <p className="error">{error}</p>}
      {result && (
        <p className="success">
          Saved “{result.source.list_title}”: {result.items_created} new {result.items_created === 1 ? media.noun : media.noun_plural},{" "}
          {result.items_matched} already in your library from other lists.
        </p>
      )}

      {preview && (
        <div className="card">
          <h3>Review before saving</h3>
          <div className="row wrap">
            <label className="grow">
              <span>List name</span>
              <input value={preview.list_title} onChange={(e) => setPreview({ ...preview, list_title: e.target.value })} />
            </label>
            <label>
              <span>Site</span>
              <input value={preview.site_name} onChange={(e) => setPreview({ ...preview, site_name: e.target.value })} />
            </label>
            <label className="narrow">
              <span>List year</span>
              <input
                inputMode="numeric"
                value={preview.list_year ?? ""}
                onChange={(e) => setPreview({ ...preview, list_year: num(e.target.value) })}
              />
            </label>
          </div>
          <div className="row wrap">
            <label className="grow">
              <span>Genre of the whole list</span>
              <input
                placeholder="e.g. Crime fiction (optional)"
                value={preview.list_genre ?? ""}
                onChange={(e) => setPreview({ ...preview, list_genre: e.target.value || null })}
              />
            </label>
            {media.has_fiction && (
              <label>
                <span>Whole list is</span>
                <FictionSelect value={preview.list_fiction} onChange={(list_fiction) => setPreview({ ...preview, list_fiction })} blank="Mixed / not sure" />
              </label>
            )}
          </div>
          <p className="muted small">
            These apply to {media.noun_plural} that don't have their own genre{media.has_fiction ? " or fiction / nonfiction setting" : ""} below.
          </p>
          {preview.warnings.map((w) => (
            <p key={w} className="warning">
              {w}
            </p>
          ))}
          <p className="muted small">
            Found {entries.length} {media.noun_plural} (method: {preview.strategy}). Fix anything that looks wrong.
          </p>

          <div className="table-wrap">
            <table className="entries">
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>{media.creator_label}</th>
                  <th>Title</th>
                  <th>Year</th>
                  <th>Genre</th>
                  {media.has_fiction && <th>Fiction / nonfiction</th>}
                  <th />
                </tr>
              </thead>
              <tbody>
                {entries.map((x, i) => (
                  <tr key={i}>
                    <td className="narrow">
                      <input inputMode="numeric" value={x.rank ?? ""} onChange={(e) => edit(i, { rank: num(e.target.value) })} />
                    </td>
                    <td>
                      <input value={x.creator} onChange={(e) => edit(i, { creator: e.target.value })} />
                    </td>
                    <td>
                      <input value={x.title} onChange={(e) => edit(i, { title: e.target.value })} />
                    </td>
                    <td className="narrow">
                      <input
                        inputMode="numeric"
                        value={x.release_year ?? ""}
                        onChange={(e) => edit(i, { release_year: num(e.target.value) })}
                      />
                    </td>
                    <td>
                      <input
                        value={x.genre ?? ""}
                        placeholder={preview.list_genre ?? ""}
                        onChange={(e) => edit(i, { genre: e.target.value || null })}
                      />
                    </td>
                    {media.has_fiction && (
                      <td>
                        <FictionSelect
                          value={x.fiction ?? null}
                          onChange={(fiction) => edit(i, { fiction })}
                          blank={fictionLabel(preview.list_fiction) ? `(${fictionLabel(preview.list_fiction)})` : "—"}
                        />
                      </td>
                    )}
                    <td>
                      <button className="link-btn" onClick={() => setEntries((xs) => xs.filter((_, j) => j !== i))} aria-label="Remove row">
                        ✕
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="row">
            <button
              className="btn btn-ghost"
              onClick={() => setEntries((xs) => [...xs, { creator: "", title: "", rank: null, release_year: preview.list_year }])}
            >
              + Add row
            </button>
            <span className="grow" />
            <button className="btn btn-ghost" onClick={() => setPreview(null)}>
              Cancel
            </button>
            <button className="btn btn-primary" onClick={save} disabled={busy || !entries.length || !preview.list_title.trim()}>
              Save {entries.length} {media.noun_plural}
            </button>
          </div>
        </div>
      )}

      <div className="card">
        <h3>Your {media.label.toLowerCase()} lists</h3>
        {sources.length === 0 && <p className="muted">None yet.</p>}
        <ul className="sources">
          {sources.map((s) => (
            <li key={s.id}>
              <div>
                <a href={s.url} target="_blank" rel="noreferrer">
                  {s.list_title}
                </a>
                <span className="muted small">
                  {" "}
                  {s.site_name} · {s.item_count} {media.noun_plural}{s.list_year ? ` · ${s.list_year}` : ""}
                </span>
              </div>
              <button className="link-btn small" onClick={() => removeSource(s)}>
                Remove
              </button>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

function FictionSelect({ value, onChange, blank }: { value: boolean | null; onChange: (v: boolean | null) => void; blank: string }) {
  return (
    <select value={value === null ? "" : String(value)} onChange={(e) => onChange(e.target.value === "" ? null : e.target.value === "true")}>
      <option value="">{blank}</option>
      <option value="true">Fiction</option>
      <option value="false">Nonfiction</option>
    </select>
  );
}
