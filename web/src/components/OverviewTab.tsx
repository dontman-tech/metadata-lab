import { useEffect, useState } from "react";
import { downloadUrl, previewUrl } from "../lib/api";
import {
  classNames,
  copyText,
  formatBytes,
  formatDate,
  formatValue,
  shortHash,
} from "../lib/format";
import type { Inspect, Tab } from "../lib/types";
import { Icon } from "./Icon";
import { PayloadCard } from "./PayloadCard";

function Capability({
  label,
  state,
  detail,
}: {
  label: string;
  state: "on" | "read" | "off";
  detail: string;
}) {
  return (
    <div className={classNames("capability", `is-${state}`)}>
      <span className="capability-icon">
        <Icon
          name={state === "off" ? "lock" : state === "read" ? "layers" : "check"}
          size={13}
        />
      </span>
      <span className="capability-copy">
        <strong>{label}</strong>
        <span className="mono">{detail}</span>
      </span>
    </div>
  );
}

function storageText(storage: string): string {
  if (storage === "xmp") return "XMP namespace";
  if (storage === "ooxml") return "OOXML custom props";
  if (storage === "odf") return "ODF user-defined";
  return "Unsupported";
}

export function OverviewTab({
  inspect,
  onNavigate,
  notify,
}: {
  inspect: Inspect;
  onNavigate: (tab: Tab) => void;
  notify: (kind: "success" | "error" | "info", title: string, detail?: string) => void;
}) {
  const { file, preview, capabilities } = inspect;
  const [previewFailed, setPreviewFailed] = useState(false);

  useEffect(() => {
    setPreviewFailed(false);
  }, [file.id, file.sha256]);

  const technical = inspect.metadata.groups.filter((group) =>
    ["File", "Composite", "JFIF"].includes(group.name),
  );
  const coverage =
    inspect.metadata.tagCount > 0
      ? Math.round(
          (inspect.metadata.editableCount / inspect.metadata.tagCount) * 100,
        )
      : 0;

  const copy = async (text: string, label: string) => {
    await copyText(text);
    notify("success", `${label} copied`);
  };

  return (
    <div className="tab-body overview">
      <div className="overview-top">
        <section className="panel preview-panel">
          <div className="panel-head">
            <span className="eyebrow">Preview</span>
            <span className="mono dim">{file.label}</span>
          </div>
          <div className={classNames("preview-stage", `preview-${preview.kind}`)}>
            {preview.kind === "image" && !previewFailed ? (
              <img
                className="preview-image"
                src={previewUrl(file.id, file.sha256)}
                alt={file.name}
                onError={() => setPreviewFailed(true)}
              />
            ) : null}
            {preview.kind === "image" && previewFailed ? (
              <div className="preview-none">
                <Icon name="image" size={30} />
                <span>This browser cannot preview {file.label}.</span>
                <a className="btn btn-ghost btn-sm" href={downloadUrl(file.id)}>
                  <Icon name="download" size={14} />
                  Download instead
                </a>
              </div>
            ) : null}
            {preview.kind === "pdf" ? (
              <iframe
                className="preview-frame"
                src={previewUrl(file.id, file.sha256)}
                title={file.name}
              />
            ) : null}
            {preview.kind === "text" ? (
              <pre className="preview-text">
                {preview.text || "No extractable text in this document."}
              </pre>
            ) : null}
            {preview.kind === "none" ? (
              <div className="preview-none">
                <Icon name="file" size={30} />
                <span>No inline preview for this format</span>
              </div>
            ) : null}
          </div>
        </section>

        <section className="panel properties-panel">
          <div className="panel-head">
            <span className="eyebrow">Properties</span>
            <span className="mono dim">READ-ONLY</span>
          </div>
          <dl className="property-grid">
            <div>
              <dt>Type</dt>
              <dd className="mono">{file.fileType}</dd>
            </div>
            <div>
              <dt>Size</dt>
              <dd className="mono">
                {formatBytes(file.size)}
                {file.originalSize !== file.size ? (
                  <span className="dim">
                    {" "}
                    / orig {formatBytes(file.originalSize)}
                  </span>
                ) : null}
              </dd>
            </div>
            <div>
              <dt>MIME</dt>
              <dd className="mono break">{file.mime}</dd>
            </div>
            <div>
              <dt>{file.pageCount ? "Pages" : "Dimensions"}</dt>
              <dd className="mono">
                {file.dimensions
                  ? `${file.dimensions.width} × ${file.dimensions.height}`
                  : file.pageCount
                    ? `${file.pageCount}`
                    : "—"}
              </dd>
            </div>
            <div>
              <dt>Created</dt>
              <dd className="mono">{formatDate(file.createdAt)}</dd>
            </div>
            <div>
              <dt>Versions</dt>
              <dd className="mono">{inspect.versions.length}</dd>
            </div>
            <div className="property-wide">
              <dt>SHA-256</dt>
              <dd className="mono hash-row">
                <span title={file.sha256}>{shortHash(file.sha256, 22)}…</span>
                <button
                  type="button"
                  className="copy-inline"
                  onClick={() => copy(file.sha256, "SHA-256")}
                  aria-label="Copy full SHA-256"
                >
                  <Icon name="copy" size={12} />
                </button>
              </dd>
            </div>
          </dl>

          <div className="cap-grid">
            <Capability
              label="XMP"
              state={
                capabilities.xmp.write ? "on" : capabilities.xmp.read ? "read" : "off"
              }
              detail={
                capabilities.xmp.write
                  ? "read / write"
                  : capabilities.xmp.read
                    ? "read only"
                    : "not supported"
              }
            />
            <Capability
              label="Tags"
              state={capabilities.tags.write ? "on" : "read"}
              detail={capabilities.tags.write ? "writable" : "read only"}
            />
            <Capability
              label="Office props"
              state={capabilities.officeProps ? "on" : "off"}
              detail={capabilities.officeProps ? "native" : "n/a"}
            />
            <Capability
              label="Payload"
              state={
                capabilities.payload.storage === "none" ? "off" : "on"
              }
              detail={storageText(capabilities.payload.storage)}
            />
          </div>
        </section>
      </div>

      <div className="overview-bottom">
        <PayloadCard
          payload={inspect.payload}
          onNavigate={() => onNavigate("embed")}
          notify={notify}
        />

        <section className="panel coverage-panel">
          <div className="panel-head">
            <span className="eyebrow">Metadata coverage</span>
            <span className="mono dim">
              {inspect.metadata.editableCount}/{inspect.metadata.tagCount} writable
            </span>
          </div>
          <div className="coverage-bar" aria-hidden="true">
            <span style={{ width: `${coverage}%` }} />
          </div>
          <div className="coverage-legend mono">
            <span>
              <i className="legend-dot lime" /> {inspect.metadata.editableCount} editable
            </span>
            <span>
              <i className="legend-dot dim" />{" "}
              {inspect.metadata.tagCount - inspect.metadata.editableCount} read-only
            </span>
            <span className="coverage-percent">{coverage}%</span>
          </div>

          <div className="group-counts">
            {inspect.metadata.groups.slice(0, 8).map((group) => (
              <span className="group-count mono" key={group.name}>
                <span>{group.name}</span>
                <strong>{group.tags.length}</strong>
              </span>
            ))}
          </div>

          <div className="technical-block">
            <div className="technical-head">
              <span className="eyebrow">Technical tags</span>
              <button
                type="button"
                className="copy-inline"
                onClick={() =>
                  copy(
                    JSON.stringify(
                      Object.fromEntries(
                        technical.flatMap((group) =>
                          group.tags.map((tag) => [tag.tag, tag.value]),
                        ),
                      ),
                      null,
                      2,
                    ),
                    "Technical tags",
                  )
                }
                aria-label="Copy technical tags"
              >
                <Icon name="copy" size={12} />
              </button>
            </div>
            <div className="technical-list">
              {technical.flatMap((group) =>
                group.tags.slice(0, 12).map((tag) => (
                  <div className="technical-row" key={tag.tag}>
                    <span className="technical-name mono">{tag.name}</span>
                    <span className="technical-value mono">
                      {formatValue(tag.value)}
                    </span>
                  </div>
                )),
              )}
              {technical.length === 0 ? (
                <span className="mono dim">No technical tags reported.</span>
              ) : null}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
