import { useState } from "react";
import { downloadUrl, revertFile } from "../lib/api";
import {
  classNames,
  formatBytes,
  formatDate,
  shortHash,
} from "../lib/format";
import type { Inspect } from "../lib/types";
import { Icon } from "./Icon";
import { ConfirmDialog } from "./Modal";

export function HistoryTab({
  inspect,
  onInspect,
  notify,
}: {
  inspect: Inspect;
  onInspect: (data: Inspect) => void;
  notify: (kind: "success" | "error" | "info", title: string, detail?: string) => void;
}) {
  const [confirmVersion, setConfirmVersion] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const current = inspect.versions.length - 1;
  const versions = [...inspect.versions].reverse();

  const restore = async (version: number) => {
    setBusy(true);
    try {
      const data = await revertFile(inspect.file.id, version);
      onInspect(data);
      setConfirmVersion(null);
      notify("success", `Restored version ${version}`);
    } catch (error) {
      notify(
        "error",
        "Could not restore version",
        error instanceof Error ? error.message : "Unknown error",
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="tab-body history">
      <div className="history-head">
        <div>
          <span className="eyebrow">Version history</span>
          <h3>{inspect.file.name}</h3>
        </div>
        <span className="mono dim">
          {versions.length} snapshot{versions.length === 1 ? "" : "s"} · session
          only
        </span>
      </div>

      <div className="timeline">
        {versions.map((version) => (
          <div
            className={classNames(
              "timeline-item",
              version.n === current && "is-current",
            )}
            key={version.n}
          >
            <div className="timeline-marker" aria-hidden="true">
              <span />
            </div>
            <div className="timeline-card panel">
              <div className="timeline-top">
                <div className="timeline-title">
                  <span className="version-no mono">v{version.n}</span>
                  <h3>{version.label}</h3>
                </div>
                <div className="timeline-badges">
                  {version.n === 0 ? (
                    <span className="status-chip">ORIGINAL</span>
                  ) : null}
                  {version.n === current ? (
                    <span className="status-chip is-on">CURRENT</span>
                  ) : null}
                </div>
              </div>
              <div className="timeline-meta mono">
                <span>{formatDate(version.ts)}</span>
                <span className="meta-dot" />
                <span>{formatBytes(version.size)}</span>
                <span className="meta-dot" />
                <span title={version.sha256}>
                  sha {shortHash(version.sha256, 14)}
                </span>
              </div>
              <div className="timeline-actions">
                <a
                  className="btn btn-ghost btn-xs"
                  href={downloadUrl(inspect.file.id, version.n)}
                >
                  <Icon name="download" size={13} />
                  Download
                </a>
                <button
                  type="button"
                  className="btn btn-ghost btn-xs"
                  onClick={() => setConfirmVersion(version.n)}
                  disabled={version.n === current || busy}
                >
                  <Icon name="undo" size={13} />
                  Restore
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>

      <p className="side-note">
        Every write creates a snapshot. Restoring a version adds a new snapshot,
        so nothing is lost. Session files expire after 12 hours.
      </p>

      <ConfirmDialog
        open={confirmVersion !== null}
        title={`Restore version ${confirmVersion ?? ""}?`}
        message="The current file will be replaced by this snapshot. A new version will be added to history so you can move forward again."
        confirmLabel="Restore version"
        busy={busy}
        onConfirm={() => {
          if (confirmVersion !== null) void restore(confirmVersion);
        }}
        onCancel={() => setConfirmVersion(null)}
      />
    </div>
  );
}
