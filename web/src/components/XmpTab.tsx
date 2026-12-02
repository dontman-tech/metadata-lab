import { useEffect, useState } from "react";
import {
  formatXmp,
  repairXmp,
  sidecarUrl,
  updateXmp,
  validateXmp,
} from "../lib/api";
import { classNames, copyText, formatBytes } from "../lib/format";
import { useSaveShortcut } from "../lib/hooks";
import type { Inspect } from "../lib/types";
import { CodeEditor } from "./CodeEditor";
import { Icon } from "./Icon";

const STARTER_PACKET = `<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="MetaForge 1.0">
  <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
    <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">
      <dc:title>
        <rdf:Alt>
          <rdf:li xml:lang="x-default">Untitled</rdf:li>
        </rdf:Alt>
      </dc:title>
    </rdf:Description>
  </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>`;

export function XmpTab({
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
  const initial = inspect.xmp.packet;
  const [draft, setDraft] = useState(initial);
  const [validation, setValidation] = useState({
    valid: inspect.xmp.valid,
    error: inspect.xmp.error,
    position: inspect.xmp.errorPosition,
  });
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(false);
  const [formatting, setFormatting] = useState(false);
  const [repairing, setRepairing] = useState(false);

  const dirty = draft !== initial;
  const size = new Blob([draft]).size;

  useEffect(() => {
    setDirty(dirty);
  }, [dirty, setDirty]);

  const apply = async () => {
    if (busy || !dirty) return;
    setBusy(true);
    try {
      const data = await updateXmp(inspect.file.id, draft);
      onInspect(data);
      notify("success", "XMP packet saved", "The packet was embedded in the file.");
    } catch (error) {
      notify(
        "error",
        "Could not save XMP packet",
        error instanceof Error ? error.message : "Unknown error",
      );
    } finally {
      setBusy(false);
    }
  };

  useSaveShortcut(apply, dirty && inspect.xmp.writable);

  const check = async () => {
    setChecking(true);
    try {
      const result = await validateXmp(draft);
      setValidation(result);
      if (result.valid) notify("success", "Packet is valid XML");
      else notify("error", "Packet is invalid", result.error ?? undefined);
    } catch (error) {
      notify(
        "error",
        "Validation failed",
        error instanceof Error ? error.message : "Unknown error",
      );
    } finally {
      setChecking(false);
    }
  };

  const format = async () => {
    setFormatting(true);
    try {
      const result = await formatXmp(draft);
      setDraft(result.packet);
      setValidation({ valid: true, error: null, position: null });
      notify("success", "Packet formatted");
    } catch (error) {
      notify(
        "error",
        "Could not format packet",
        error instanceof Error ? error.message : "Unknown error",
      );
    } finally {
      setFormatting(false);
    }
  };

  const repair = async () => {
    setRepairing(true);
    try {
      const result = await repairXmp(draft);
      if (!result.valid || !result.packet) {
        setValidation({
          valid: false,
          error: result.error,
          position: result.position,
        });
        notify(
          "error",
          "Packet could not be repaired",
          result.error ?? "The packet is too damaged to recover automatically.",
        );
        return;
      }
      setDraft(result.packet);
      setValidation({ valid: true, error: null, position: null });
      notify("success", "Packet repaired", result.changes.join(" "));
    } catch (error) {
      notify(
        "error",
        "Could not repair packet",
        error instanceof Error ? error.message : "Unknown error",
      );
    } finally {
      setRepairing(false);
    }
  };

  if (!inspect.xmp.supported) {
    return (
      <div className="tab-body xmp">
        <div className="empty-panel tall">
          <span className="empty-panel-icon">
            <Icon name="xmp" size={30} />
          </span>
          <h3>No embedded XMP packet</h3>
          <p>
            {inspect.xmp.note ??
              "This format stores metadata outside an XMP packet."}
          </p>
          <div className="empty-panel-actions">
            <a
              className="btn btn-primary btn-sm"
              href={sidecarUrl(inspect.file.id)}
            >
              <Icon name="download" size={14} />
              Export XMP sidecar
            </a>
          </div>
          <p className="form-hint mono">
            A sidecar is a standalone .xmp file you can deliver next to the
            document. It does not modify the original file.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="tab-body xmp">
      <div className="xmp-head">
        <div className="xmp-status">
          <span
            className={classNames(
              "status-chip",
              inspect.xmp.present ? "is-on" : "is-off",
            )}
          >
            {inspect.xmp.present ? "PACKET PRESENT" : "NO PACKET"}
          </span>
          <span
            className={classNames(
              "status-chip",
              validation.valid ? "is-on" : "is-bad",
            )}
          >
            {validation.valid ? "VALID" : "INVALID"}
          </span>
          <span className="status-chip mono">{formatBytes(size)}</span>
          <span className="status-chip mono">
            {inspect.xmp.namespaces.length} NS
          </span>
          {dirty ? (
            <span className="status-chip is-warn">UNSAVED</span>
          ) : null}
        </div>
        <div className="xmp-actions">
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => copyText(draft).then(() => notify("success", "Packet copied"))}
            disabled={!draft}
          >
            <Icon name="copy" size={14} />
            Copy
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={format}
            disabled={formatting || !draft.trim()}
          >
            <Icon name="code" size={14} />
            {formatting ? "Formatting…" : "Format"}
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={check}
            disabled={checking || !draft.trim()}
          >
            <Icon name="shield" size={14} />
            {checking ? "Checking…" : "Validate"}
          </button>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={repair}
            disabled={repairing || !draft.trim()}
          >
            <Icon name="refresh" size={14} />
            {repairing ? "Repairing…" : "Repair"}
          </button>
          <a
            className="btn btn-ghost btn-sm"
            href={sidecarUrl(inspect.file.id)}
          >
            <Icon name="download" size={14} />
            Sidecar
          </a>
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={() => {
              setDraft(initial);
              setValidation({
                valid: inspect.xmp.valid,
                error: inspect.xmp.error,
                position: inspect.xmp.errorPosition,
              });
            }}
            disabled={!dirty}
          >
            <Icon name="undo" size={14} />
            Reset
          </button>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={apply}
            disabled={!dirty || busy || !inspect.xmp.writable}
          >
            {busy ? "Saving…" : "Apply packet"}
          </button>
        </div>
      </div>

      <div className="xmp-layout">
        <section className="panel xmp-editor-panel">
          <div className="panel-head">
            <span className="eyebrow">Raw packet</span>
            <span className="mono dim">
              {inspect.xmp.writable ? "READ / WRITE" : "READ ONLY"}
            </span>
          </div>

          {draft.trim() ? (
            <CodeEditor
              value={draft}
              onChange={setDraft}
              language="xml"
              errorLine={validation.position?.line ?? null}
              height="100%"
              readOnly={!inspect.xmp.writable}
            />
          ) : (
            <div className="xmp-empty">
              <span className="empty-panel-icon">
                <Icon name="xmp" size={28} />
              </span>
              <h3>This file has no XMP packet</h3>
              <p>
                Start with a minimal packet or paste your own XML into the
                editor.
              </p>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => setDraft(STARTER_PACKET)}
              >
                <Icon name="plus" size={14} />
                Create starter packet
              </button>
            </div>
          )}
        </section>

        <aside className="xmp-side">
          <section className="panel side-card">
            <div className="panel-head">
              <span className="eyebrow">Validation</span>
            </div>
            {validation.valid ? (
              <div className="validation-ok">
                <Icon name="check" size={18} />
                <div>
                  <strong>Packet parses cleanly</strong>
                  <span className="mono dim">Ready to embed</span>
                </div>
              </div>
            ) : (
              <div className="validation-bad">
                <Icon name="alert" size={18} />
                <div>
                  <strong>{validation.error ?? "Invalid packet"}</strong>
                  {validation.position ? (
                    <span className="mono dim">
                      line {validation.position.line}, column{" "}
                      {validation.position.column}
                    </span>
                  ) : null}
                </div>
              </div>
            )}
          </section>

          <section className="panel side-card">
            <div className="panel-head">
              <span className="eyebrow">Namespaces</span>
              <span className="mono dim">{inspect.xmp.namespaces.length}</span>
            </div>
            <div className="namespace-list">
              {inspect.xmp.namespaces.length === 0 ? (
                <span className="mono dim">No namespaces declared.</span>
              ) : (
                inspect.xmp.namespaces.map((namespace) => (
                  <button
                    type="button"
                    className="namespace-row"
                    key={`${namespace.prefix}-${namespace.uri}`}
                    onClick={() =>
                      copyText(namespace.uri).then(() =>
                        notify("success", "Namespace URI copied"),
                      )
                    }
                    title={namespace.uri}
                  >
                    <span className="namespace-prefix mono">
                      {namespace.prefix || "default"}
                    </span>
                    <span className="namespace-uri mono">{namespace.uri}</span>
                    <Icon name="copy" size={11} />
                  </button>
                ))
              )}
            </div>
          </section>

          <section className="panel side-card">
            <div className="panel-head">
              <span className="eyebrow">Storage</span>
            </div>
            <dl className="side-props">
              <div>
                <dt>Format</dt>
                <dd className="mono">{inspect.file.fileType}</dd>
              </div>
              <div>
                <dt>Packet</dt>
                <dd className="mono">
                  {inspect.xmp.present ? formatBytes(inspect.xmp.size) : "absent"}
                </dd>
              </div>
              <div>
                <dt>Writer</dt>
                <dd className="mono">
                  {inspect.file.family === "svg" ? "MetaForge SVG" : "ExifTool"}
                </dd>
              </div>
            </dl>
            <p className="side-note">
              {inspect.xmp.note ??
                "XMP is stored as an XML packet inside the file. Replacing the packet rewrites that segment only; other metadata is preserved."}
            </p>
          </section>
        </aside>
      </div>
    </div>
  );
}
