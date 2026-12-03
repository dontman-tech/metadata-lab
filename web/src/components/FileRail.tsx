import { useRef, useState } from "react";
import type { AppMeta, FileSummary } from "../lib/types";
import { classNames, familyTone, formatBytes } from "../lib/format";
import { Icon, type IconName } from "./Icon";

function glyphFor(file: FileSummary): IconName {
  if (file.family === "image" || file.family === "svg") return "image";
  if (file.family === "pdf") return "pdf";
  if (file.family === "ooxml") {
    if (file.fileType === "XLSX" || file.fileType === "XLSM") return "sheet";
    if (file.fileType === "PPTX" || file.fileType === "PPTM") return "slides";
    return "doc";
  }
  if (file.family === "odf") return file.fileType === "ODS" ? "sheet" : "doc";
  return "file";
}

export function FileRail({
  files,
  activeId,
  payloadMap,
  onSelect,
  onUpload,
  meta,
}: {
  files: FileSummary[];
  activeId: string | null;
  payloadMap: Record<string, boolean>;
  onSelect: (id: string) => void;
  onUpload: (files: File[]) => void;
  meta: AppMeta | null;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (list: FileList | null) => {
    if (!list || list.length === 0) return;
    onUpload(Array.from(list));
  };

  return (
    <aside className={classNames("rail", files.length === 0 && "is-empty")}>
      <input
        ref={inputRef}
        type="file"
        multiple
        className="visually-hidden"
        onChange={(event) => {
          handleFiles(event.target.files);
          event.target.value = "";
        }}
      />

      <button
        className={classNames("rail-drop", dragging && "is-dragging")}
        onClick={() => inputRef.current?.click()}
        onDragOver={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          event.stopPropagation();
          setDragging(false);
          handleFiles(event.dataTransfer.files);
        }}
      >
        <span className="rail-drop-icon">
          <Icon name="upload" size={18} />
        </span>
        <span className="rail-drop-copy">
          <span className="rail-drop-title">Drop a file</span>
          <span className="rail-drop-sub mono">or click to browse</span>
        </span>
        <Icon name="plus" size={14} className="rail-drop-plus" />
      </button>

      <div className="rail-section">
        <span className="eyebrow">Session files</span>
        <span className="rail-count mono">{String(files.length).padStart(2, "0")}</span>
      </div>

      <div className="rail-list">
        {files.length === 0 ? (
          <div className="rail-empty mono">
            No files in this session.
            <br />
            Drop one above to begin.
          </div>
        ) : (
          files.map((file) => (
            <button
              key={file.id}
              className={classNames(
                "rail-item",
                file.id === activeId && "is-active",
              )}
              onClick={() => onSelect(file.id)}
              title={file.name}
            >
              <span className={classNames("rail-glyph", familyTone(file.family))}>
                <Icon name={glyphFor(file)} size={17} />
              </span>
              <span className="rail-info">
                <span className="rail-name">{file.name}</span>
                <span className="rail-meta mono">
                  {file.fileType} · {formatBytes(file.size)}
                </span>
              </span>
              <span className="rail-badges">
                {payloadMap[file.id] ? (
                  <span className="rail-badge payload" title="Embedded payload">
                    <Icon name="payload" size={11} />
                  </span>
                ) : null}
                <span className="rail-badge mono">{file.versions}</span>
              </span>
            </button>
          ))
        )}
      </div>

      <div className="rail-footer">
        <div className="rail-status">
          <span className="status-led" aria-hidden="true" />
          <span className="mono">ENGINE ONLINE</span>
        </div>
        <div className="rail-status dim mono">
          {meta?.formats.length ?? 15} FORMATS · v{meta?.app.version ?? "1.0.0"}
        </div>
      </div>
    </aside>
  );
}
