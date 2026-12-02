import { copyText, formatBytes, formatDate } from "../lib/format";
import type { PayloadInfo } from "../lib/types";
import { Barcode } from "./Barcode";
import { Icon } from "./Icon";

function storageLabel(storage: string): string {
  if (storage === "xmp") return "XMP · mf: namespace";
  if (storage === "ooxml") return "OOXML · custom properties";
  if (storage === "odf") return "ODF · user-defined";
  return "Not supported";
}

export function PayloadCard({
  payload,
  onLoad,
  onNavigate,
  notify,
}: {
  payload: PayloadInfo;
  onLoad?: () => void;
  onNavigate?: () => void;
  notify: (kind: "success" | "error" | "info", title: string, detail?: string) => void;
}) {
  if (!payload.present || !payload.data) {
    return (
      <section className="payload-card is-empty">
        <div className="payload-card-head">
          <span className="eyebrow">Embedded payload</span>
          <span className="mono dim">NONE</span>
        </div>
        <div className="payload-empty-body">
          <span className="payload-empty-icon">
            <Icon name="payload" size={22} />
          </span>
          <div>
            <h3>No payload sealed in this file</h3>
            <p>
              Embed a prompt, code snippet, provenance notes or custom fields
              inside the file metadata.
            </p>
          </div>
          {onNavigate ? (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={onNavigate}
            >
              Compose payload
              <Icon name="arrow-right" size={14} />
            </button>
          ) : null}
        </div>
      </section>
    );
  }

  const data = payload.data;
  const codeLines = data.code ? data.code.split("\n") : [];
  const previewCode = codeLines.slice(0, 6).join("\n");

  const copy = async (text: string, label: string) => {
    if (!text) {
      notify("info", `No ${label.toLowerCase()} in this payload`);
      return;
    }
    await copyText(text);
    notify("success", `${label} copied`);
  };

  return (
    <section className="payload-card">
      <div className="payload-card-head">
        <span className="eyebrow">Sealed payload</span>
        <span className="chip chip-lime mono">{storageLabel(payload.storage)}</span>
      </div>

      <div className="payload-title-row">
        <div className="payload-title">
          <h3>{data.title || "Untitled payload"}</h3>
          <span className="mono dim">
            ID {data.id || "—"} · {formatDate(data.createdAt)}
          </span>
        </div>
        <Barcode value={payload.fingerprint} />
      </div>

      <div className="payload-fingerprint">
        <span className="mono dim">FINGERPRINT</span>
        <strong className="mono">{payload.fingerprint || "—"}</strong>
        <span className="mono dim">{formatBytes(payload.size)}</span>
      </div>

      {data.prompt ? <p className="payload-prompt">{data.prompt}</p> : null}

      {previewCode ? (
        <pre className="payload-code">
          {previewCode}
          {codeLines.length > 6 ? "\n…" : ""}
        </pre>
      ) : null}

      {data.tags.length ? (
        <div className="payload-tags">
          {data.tags.map((tag) => (
            <span className="tag-chip" key={tag}>
              {tag}
            </span>
          ))}
        </div>
      ) : null}

      <div className="payload-actions">
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={() => copy(data.prompt, "Prompt")}
        >
          <Icon name="copy" size={13} />
          Prompt
        </button>
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={() => copy(data.code, "Code")}
        >
          <Icon name="code" size={13} />
          Code
        </button>
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={() => copy(JSON.stringify(data, null, 2), "Payload JSON")}
        >
          <Icon name="copy" size={13} />
          JSON
        </button>
        {onLoad ? (
          <button
            type="button"
            className="btn btn-ghost btn-sm payload-load"
            onClick={onLoad}
          >
            <Icon name="pencil" size={13} />
            Load into composer
          </button>
        ) : null}
      </div>
    </section>
  );
}
