import type { AppMeta } from "../lib/types";
import { formatBytes } from "../lib/format";
import { Icon } from "./Icon";

export function EmptyState({
  onBrowse,
  onDropFiles,
  meta,
}: {
  onBrowse: () => void;
  onDropFiles: (files: File[]) => void;
  meta: AppMeta | null;
}) {
  const maxUpload = meta ? formatBytes(meta.limits.uploadBytes) : "100 MB";
  const ttl = 12;

  return (
    <div className="empty">
      <div className="empty-grid">
        <div className="empty-copy">
          <span className="eyebrow">
            <span className="status-led" aria-hidden="true" />
            Workbench ready
          </span>
          <h1>
            Inspect the <span className="accent">invisible</span> layer.
          </h1>
          <p className="lede">
            Read and rewrite EXIF, IPTC, PDF and Office properties. Edit raw XMP
            packets. Seal prompts, code and provenance inside the files
            themselves.
          </p>
          <div className="empty-actions">
            <button type="button" className="btn btn-primary" onClick={onBrowse}>
              <Icon name="upload" size={17} />
              Browse files
            </button>
            <span className="mono dim">or drop anywhere</span>
          </div>
          <div className="feature-chips">
            <span className="feature-chip">
              <Icon name="xmp" size={14} /> XMP packets
            </span>
            <span className="feature-chip">
              <Icon name="tag" size={14} /> EXIF · IPTC · PDF
            </span>
            <span className="feature-chip">
              <Icon name="doc" size={14} /> DOCX · ODT
            </span>
            <span className="feature-chip">
              <Icon name="payload" size={14} /> Code + prompts
            </span>
          </div>
        </div>

        <div
          className="empty-drop"
          onDragOver={(event) => {
            event.preventDefault();
            event.currentTarget.classList.add("is-dragging");
          }}
          onDragLeave={(event) => {
            event.currentTarget.classList.remove("is-dragging");
          }}
          onDrop={(event) => {
            event.preventDefault();
            event.stopPropagation();
            event.currentTarget.classList.remove("is-dragging");
            if (event.dataTransfer.files.length) {
              onDropFiles(Array.from(event.dataTransfer.files));
            }
          }}
          onClick={onBrowse}
          role="button"
          tabIndex={0}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") onBrowse();
          }}
        >
          <span className="drop-corner tl" />
          <span className="drop-corner tr" />
          <span className="drop-corner bl" />
          <span className="drop-corner br" />
          <span className="drop-scan" aria-hidden="true" />
          <span className="drop-icon">
            <Icon name="upload" size={34} />
          </span>
          <span className="drop-title">Drop an image or document</span>
          <span className="drop-sub mono">
            JPEG · PNG · WEBP · TIFF · PDF · DOCX · ODT · SVG
          </span>
          <span className="drop-limit mono">MAX {maxUpload}</span>
        </div>
      </div>

      <div className="specimen" aria-hidden="true">
        <div className="specimen-head">
          <span className="mono">SPECIMEN · XMP PACKET</span>
          <span className="mono dim">mf:Payload</span>
        </div>
        <pre className="specimen-code">
          <span className="tok-pi">
            &lt;?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?&gt;
          </span>
          {"\n"}
          <span className="tok-punct">&lt;</span>
          <span className="tok-tag">x:xmpmeta</span>{" "}
          <span className="tok-attr">xmlns:x</span>=
          <span className="tok-str">"adobe:ns:meta/"</span>
          <span className="tok-punct">&gt;</span>
          {"\n  "}
          <span className="tok-punct">&lt;</span>
          <span className="tok-tag">rdf:Description</span>{" "}
          <span className="tok-attr">rdf:about</span>=
          <span className="tok-str">""</span>
          <span className="tok-punct">&gt;</span>
          {"\n    "}
          <span className="tok-punct">&lt;</span>
          <span className="tok-tag">mf:Prompt</span>
          <span className="tok-punct">&gt;</span>A lighthouse at dusk…
          <span className="tok-punct">&lt;/</span>
          <span className="tok-tag">mf:Prompt</span>
          <span className="tok-punct">&gt;</span>
          {"\n    "}
          <span className="tok-punct">&lt;</span>
          <span className="tok-tag">mf:Code</span>
          <span className="tok-punct">&gt;</span>print("hello")
          <span className="tok-punct">&lt;/</span>
          <span className="tok-tag">mf:Code</span>
          <span className="tok-punct">&gt;</span>
          {"\n  "}
          <span className="tok-punct">&lt;/</span>
          <span className="tok-tag">rdf:Description</span>
          <span className="tok-punct">&gt;</span>
          {"\n"}
          <span className="tok-punct">&lt;/</span>
          <span className="tok-tag">x:xmpmeta</span>
          <span className="tok-punct">&gt;</span>
          {"\n"}
          <span className="tok-pi">&lt;?xpacket end="w"?&gt;</span>
        </pre>
        <div className="specimen-foot">
          <span className="mono">SEALED · READ/WRITE</span>
          <span className="mono dim">NS metaforge.app/ns/1.0</span>
        </div>
      </div>

      <div className="empty-foot mono dim">
        Files stay on this machine · sessions expire after {ttl} hours · max{" "}
        {maxUpload}
      </div>
    </div>
  );
}
