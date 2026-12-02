import type { AppMeta } from "../lib/types";
import { Icon } from "./Icon";

export function TopBar({
  meta,
  fileCount,
  onNewFile,
}: {
  meta: AppMeta | null;
  fileCount: number;
  onNewFile: () => void;
}) {
  return (
    <header className="topbar">
      <div className="brand">
        <span className="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 40 40" fill="none">
            <path
              d="M20 3l14.7 8.5v17L20 37 5.3 28.5v-17z"
              stroke="var(--lime)"
              strokeWidth="1.4"
            />
            <circle cx="20" cy="20" r="3.4" fill="var(--lime)" />
            <path
              className="brand-orbit"
              d="M20 7.5a12.5 12.5 0 1 1 0 25"
              stroke="var(--lime)"
              strokeWidth="1"
              strokeDasharray="2 5"
            />
          </svg>
        </span>
        <span className="brand-text">
          <span className="brand-name">Metaforge</span>
          <span className="brand-sub">metadata workbench</span>
        </span>
      </div>

      <div className="topbar-mid">
        <span className="status-led" aria-hidden="true" />
        <span className="mono topbar-engine">
          EXIFTOOL {meta?.exiftool ?? "…"}
        </span>
        <span className="topbar-divider" aria-hidden="true" />
        <span className="mono dim topbar-scope">
          EXIF / IPTC / XMP / OOXML / ODF
        </span>
      </div>

      <div className="topbar-actions">
        <span className="topbar-count mono">
          {String(fileCount).padStart(2, "0")} FILES
        </span>
        <button className="btn btn-primary btn-sm" onClick={onNewFile}>
          <Icon name="plus" size={15} />
          New file
        </button>
      </div>
    </header>
  );
}
