import { useEffect, useMemo, useState } from "react";
import {
  embedPayload,
  emptyForm,
  estimateSize,
  formHasContent,
  formToSubmission,
  payloadToForm,
} from "../lib/api";
import { formatBytes } from "../lib/format";
import { useSaveShortcut } from "../lib/hooks";
import type { Inspect, PayloadForm } from "../lib/types";
import { CodeEditor } from "./CodeEditor";
import { ConfirmDialog } from "./Modal";
import { Icon } from "./Icon";
import { PayloadCard } from "./PayloadCard";

const LANGUAGES = [
  "python",
  "javascript",
  "typescript",
  "json",
  "sql",
  "bash",
  "html",
  "css",
  "rust",
  "go",
  "java",
  "csharp",
  "cpp",
  "ruby",
  "php",
  "markdown",
  "text",
];

function storageLabel(storage: string): string {
  if (storage === "xmp") return "XMP · mf: namespace";
  if (storage === "ooxml") return "OOXML · docProps/custom.xml";
  if (storage === "odf") return "ODF · meta.xml user-defined";
  return "No payload storage";
}

export function EmbedTab({
  inspect,
  onInspect,
  notify,
  setDirty,
}: {
  inspect: Inspect;
  onInspect: (data: Inspect) => void;
  notify: (kind: "success" | "error" | "info", title: string, detail?: string) => void;
  setDirty: (dirty: boolean) => void;
}) {
  const initialForm = useMemo(
    () => payloadToForm(inspect.payload.data),
    [inspect],
  );
  const [form, setForm] = useState<PayloadForm>(initialForm);
  const [mirror, setMirror] = useState(false);
  const [busy, setBusy] = useState(false);
  const [confirmRemove, setConfirmRemove] = useState(false);
  const [removing, setRemoving] = useState(false);

  const dirty =
    JSON.stringify(form) !== JSON.stringify(initialForm) || mirror !== false;

  useEffect(() => {
    setDirty(dirty);
  }, [dirty, setDirty]);

  const submission = formToSubmission(form);
  const size = estimateSize(submission);

  const update = <K extends keyof PayloadForm>(
    key: K,
    value: PayloadForm[K],
  ) => {
    setForm((previous) => ({ ...previous, [key]: value }));
  };

  const apply = async () => {
    if (busy) return;
    if (!formHasContent(form)) {
      notify(
        "error",
        "Payload is empty",
        "Add a prompt, code snippet, note, or custom field first.",
      );
      return;
    }
    setBusy(true);
    try {
      const data = await embedPayload(inspect.file.id, {
        payload: submission,
        mirror,
      });
      onInspect(data);
      notify(
        "success",
        inspect.payload.present ? "Payload updated" : "Payload embedded",
        `${formatBytes(size)} written to ${storageLabel(inspect.capabilities.payload.storage)}.`,
      );
    } catch (error) {
      notify(
        "error",
        "Could not embed payload",
        error instanceof Error ? error.message : "Unknown error",
      );
    } finally {
      setBusy(false);
    }
  };

  useSaveShortcut(apply, dirty);

  const remove = async () => {
    setRemoving(true);
    try {
      const data = await embedPayload(inspect.file.id, {
        mirror: false,
        remove: true,
      });
      onInspect(data);
      setConfirmRemove(false);
      notify("success", "Payload removed");
    } catch (error) {
      notify(
        "error",
        "Could not remove payload",
        error instanceof Error ? error.message : "Unknown error",
      );
    } finally {
      setRemoving(false);
    }
  };

  const loadExisting = () => {
    setForm(payloadToForm(inspect.payload.data));
    setMirror(false);
    notify("info", "Existing payload loaded into the composer");
  };

  return (
    <div className="tab-body embed">
      <div className="embed-layout">
        <div className="embed-form">
          <section className="panel composer">
            <div className="panel-head">
              <span className="eyebrow">Payload composer</span>
              <span className="mono dim">
                {storageLabel(inspect.capabilities.payload.storage)}
              </span>
            </div>

            <div className="composer-section">
              <label className="field">
                <span className="field-label mono">Prompt</span>
                <textarea
                  className="input prompt-input"
                  rows={5}
                  value={form.prompt}
                  onChange={(event) => update("prompt", event.target.value)}
                  placeholder="Describe the intent, generation prompt, or instructions that belong with this file…"
                />
              </label>
              <span className="char-count mono">
                {form.prompt.length.toLocaleString()} chars
              </span>
            </div>

            <div className="composer-section">
              <div className="field-label-row">
                <span className="field-label mono">Code</span>
                <label className="inline-field">
                  <span className="mono dim">LANG</span>
                  <input
                    className="input input-xs mono"
                    value={form.codeLanguage}
                    onChange={(event) =>
                      update("codeLanguage", event.target.value)
                    }
                    list="language-options"
                    placeholder="python"
                  />
                  <datalist id="language-options">
                    {LANGUAGES.map((language) => (
                      <option value={language} key={language} />
                    ))}
                  </datalist>
                </label>
              </div>
              <CodeEditor
                value={form.code}
                onChange={(value) => update("code", value)}
                language="text"
                height="220px"
                placeholder="Paste code, a query, a script, or a structured snippet…"
              />
            </div>

            <div className="composer-section">
              <span className="field-label mono">Context</span>
              <div className="field-grid">
                <label className="field">
                  <span className="field-label mono">Title</span>
                  <input
                    className="input"
                    value={form.title}
                    onChange={(event) => update("title", event.target.value)}
                    placeholder="Short payload title"
                  />
                </label>
                <label className="field">
                  <span className="field-label mono">Author</span>
                  <input
                    className="input"
                    value={form.author}
                    onChange={(event) => update("author", event.target.value)}
                    placeholder="Who created it"
                  />
                </label>
                <label className="field">
                  <span className="field-label mono">Model / tool</span>
                  <input
                    className="input"
                    value={form.model}
                    onChange={(event) => update("model", event.target.value)}
                    placeholder="e.g. gpt-5, camera, pipeline"
                  />
                </label>
                <label className="field">
                  <span className="field-label mono">Tags</span>
                  <input
                    className="input"
                    value={form.tags}
                    onChange={(event) => update("tags", event.target.value)}
                    placeholder="comma, separated, tags"
                  />
                </label>
              </div>
              <label className="field">
                <span className="field-label mono">Notes</span>
                <textarea
                  className="input"
                  rows={3}
                  value={form.notes}
                  onChange={(event) => update("notes", event.target.value)}
                  placeholder="Provenance, licensing, caveats, or anything a future reader should know…"
                />
              </label>
            </div>

            <div className="composer-section">
              <div className="custom-head">
                <span className="field-label mono">Custom fields</span>
                <button
                  type="button"
                  className="btn btn-ghost btn-xs"
                  onClick={() =>
                    update("custom", [...form.custom, { key: "", value: "" }])
                  }
                >
                  <Icon name="plus" size={13} />
                  Add field
                </button>
              </div>
              {form.custom.length === 0 ? (
                <p className="form-hint mono">No custom fields.</p>
              ) : null}
              {form.custom.map((item, index) => (
                <div className="custom-row" key={`custom-${index}`}>
                  <input
                    className="input input-sm mono custom-key-input"
                    value={item.key}
                    onChange={(event) =>
                      update(
                        "custom",
                        form.custom.map((entry, entryIndex) =>
                          entryIndex === index
                            ? { ...entry, key: event.target.value }
                            : entry,
                        ),
                      )
                    }
                    placeholder="key"
                  />
                  <input
                    className="input input-sm custom-value-input"
                    value={item.value}
                    onChange={(event) =>
                      update(
                        "custom",
                        form.custom.map((entry, entryIndex) =>
                          entryIndex === index
                            ? { ...entry, value: event.target.value }
                            : entry,
                        ),
                      )
                    }
                    placeholder="value"
                  />
                  <button
                    type="button"
                    className="icon-btn icon-btn-sm is-danger"
                    onClick={() =>
                      update(
                        "custom",
                        form.custom.filter(
                          (_entry, entryIndex) => entryIndex !== index,
                        ),
                      )
                    }
                    aria-label="Remove custom field"
                  >
                    <Icon name="trash" size={13} />
                  </button>
                </div>
              ))}
            </div>

            <div className="composer-section">
              <label className="checkbox-row">
                <input
                  type="checkbox"
                  checked={mirror}
                  onChange={(event) => setMirror(event.target.checked)}
                />
                <span>Mirror summary into standard metadata</span>
              </label>
              <p className="form-hint mono">
                Writes the summary to dc:description, tags to dc:subject, and
                title/creator only when those fields are empty. Existing values
                are never overwritten.
              </p>
            </div>

            <div className="composer-actions">
              <button
                type="button"
                className="btn btn-primary"
                onClick={apply}
                disabled={busy || !dirty}
              >
                <Icon name="payload" size={16} />
                {busy
                  ? "Embedding…"
                  : inspect.payload.present
                    ? "Update payload"
                    : "Embed payload"}
              </button>
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => {
                  setForm(emptyForm());
                  setMirror(false);
                }}
              >
                Clear
              </button>
              {inspect.payload.present ? (
                <button
                  type="button"
                  className="btn btn-danger-ghost"
                  onClick={() => setConfirmRemove(true)}
                >
                  <Icon name="trash" size={15} />
                  Remove payload
                </button>
              ) : null}
              <span className="composer-size mono dim">
                {formatBytes(size)} · {dirty ? "unsaved" : "synced"}
              </span>
            </div>
          </section>
        </div>

        <aside className="embed-side">
          <PayloadCard
            payload={inspect.payload}
            onLoad={inspect.payload.present ? loadExisting : undefined}
            notify={notify}
          />

          <section className="panel manifest-panel">
            <div className="panel-head">
              <span className="eyebrow">Manifest preview</span>
              <span className="mono dim">{formatBytes(size)}</span>
            </div>
            <pre className="manifest-code">
              {JSON.stringify(submission, null, 2)}
            </pre>
            <div className="manifest-foot">
              <span className="mono dim">TARGET</span>
              <span className="mono">
                {storageLabel(inspect.capabilities.payload.storage)}
              </span>
            </div>
          </section>

          <p className="side-note">
            Payloads live in metadata, not in the rendered document. Open the XMP
            tab to inspect the raw packet, or the Metadata tab to see the mirrored
            standard fields.
          </p>
        </aside>
      </div>

      <ConfirmDialog
        open={confirmRemove}
        title="Remove embedded payload?"
        message="This deletes the MetaForge payload fields from this file. The prompt, code, and custom fields will be lost. A version is kept in History so you can restore it."
        confirmLabel="Remove payload"
        danger
        busy={removing}
        onConfirm={remove}
        onCancel={() => setConfirmRemove(false)}
      />
    </div>
  );
}
