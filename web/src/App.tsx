import { useCallback, useEffect, useRef, useState } from "react";
import { deleteFile, getFile, getMeta, listFiles, uploadFile } from "./lib/api";
import { formatBytes } from "./lib/format";
import type {
  AppMeta,
  FileSummary,
  Inspect,
  Tab,
  ToastMessage,
} from "./lib/types";
import { EmptyState } from "./components/EmptyState";
import { EmbedTab } from "./components/EmbedTab";
import { FileHeader } from "./components/FileHeader";
import { FileRail } from "./components/FileRail";
import { HistoryTab } from "./components/HistoryTab";
import { Icon } from "./components/Icon";
import { MetadataTab } from "./components/MetadataTab";
import { ConfirmDialog } from "./components/Modal";
import { OverviewTab } from "./components/OverviewTab";
import { Tabs } from "./components/Tabs";
import { ToastStack } from "./components/Toast";
import { TopBar } from "./components/TopBar";
import { XmpTab } from "./components/XmpTab";

function summaryFromInspect(data: Inspect): FileSummary {
  return {
    id: data.file.id,
    name: data.file.name,
    size: data.file.size,
    mime: data.file.mime,
    fileType: data.file.fileType,
    family: data.file.family,
    label: data.file.label,
    createdAt: data.file.createdAt,
    versions: data.versions.length,
  };
}

function LoadingState() {
  return (
    <div className="loading-state">
      <div className="loading-bar">
        <span />
      </div>
      <div className="skeleton skeleton-title" />
      <div className="skeleton skeleton-sub" />
      <div className="skeleton-grid">
        <div className="skeleton skeleton-panel" />
        <div className="skeleton skeleton-panel" />
      </div>
      <div className="skeleton skeleton-panel wide" />
    </div>
  );
}

function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry: () => void;
}) {
  return (
    <div className="empty-panel tall error-state">
      <span className="empty-panel-icon">
        <Icon name="alert" size={28} />
      </span>
      <h3>Could not load this file</h3>
      <p className="mono">{message}</p>
      <button type="button" className="btn btn-primary btn-sm" onClick={onRetry}>
        <Icon name="refresh" size={14} />
        Retry
      </button>
    </div>
  );
}

export default function App() {
  const [meta, setMeta] = useState<AppMeta | null>(null);
  const [files, setFiles] = useState<FileSummary[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [inspect, setInspect] = useState<Inspect | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [payloadMap, setPayloadMap] = useState<Record<string, boolean>>({});
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [dirty, setDirty] = useState<Record<Tab, boolean>>({
    overview: false,
    metadata: false,
    xmp: false,
    embed: false,
    history: false,
  });
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [dragOver, setDragOver] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const skipFetchRef = useRef<string | null>(null);
  const toastCounter = useRef(0);

  const notify = useCallback(
    (
      kind: "success" | "error" | "info",
      title: string,
      detail?: string,
    ) => {
      const id = ++toastCounter.current;
      setToasts((previous) => [
        ...previous.slice(-3),
        { id, kind, title, detail },
      ]);
      window.setTimeout(() => {
        setToasts((previous) => previous.filter((toast) => toast.id !== id));
      }, 5200);
    },
    [],
  );

  const setTabDirty = useCallback((target: Tab, value: boolean) => {
    setDirty((previous) =>
      previous[target] === value ? previous : { ...previous, [target]: value },
    );
  }, []);

  const applyInspect = useCallback((data: Inspect) => {
    setInspect(data);
    setFiles((previous) =>
      previous.map((file) =>
        file.id === data.file.id ? summaryFromInspect(data) : file,
      ),
    );
    setPayloadMap((previous) => ({
      ...previous,
      [data.file.id]: data.payload.present,
    }));
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [metaData, list] = await Promise.all([
          getMeta().catch(() => null),
          listFiles(),
        ]);
        if (cancelled) return;
        if (metaData) setMeta(metaData);
        setFiles(list.files);
        if (list.files.length > 0) setActiveId(list.files[0].id);
        else setLoading(false);
      } catch (caught) {
        if (cancelled) return;
        setError(
          caught instanceof Error ? caught.message : "Could not reach the server",
        );
        setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!activeId) {
      setInspect(null);
      setLoading(false);
      return;
    }
    if (skipFetchRef.current === activeId) {
      skipFetchRef.current = null;
      setLoading(false);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);
    setInspect(null);

    getFile(activeId)
      .then((data) => {
        if (cancelled) return;
        setInspect(data);
        setPayloadMap((previous) => ({
          ...previous,
          [data.file.id]: data.payload.present,
        }));
      })
      .catch((caught) => {
        if (cancelled) return;
        setError(
          caught instanceof Error ? caught.message : "Could not load this file",
        );
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [activeId]);

  useEffect(() => {
    setDirty({
      overview: false,
      metadata: false,
      xmp: false,
      embed: false,
      history: false,
    });
  }, [inspect?.file.sha256]);

  const handleUpload = useCallback(
    async (incoming: File[]) => {
      if (incoming.length === 0) return;
      setUploading(true);
      const added: FileSummary[] = [];
      let last: Inspect | null = null;

      for (const file of incoming) {
        try {
          const data = await uploadFile(file);
          added.push(summaryFromInspect(data));
          last = data;
          setPayloadMap((previous) => ({
            ...previous,
            [data.file.id]: data.payload.present,
          }));
        } catch (caught) {
          notify(
            "error",
            `Could not add ${file.name}`,
            caught instanceof Error ? caught.message : "Unknown error",
          );
        }
      }

      setUploading(false);

      if (added.length > 0 && last) {
        setFiles((previous) => {
          const known = new Set(previous.map((file) => file.id));
          const fresh = added.filter((file) => !known.has(file.id)).reverse();
          return [...fresh, ...previous];
        });
        if (activeId === last.file.id) {
          setInspect(last);
        } else {
          skipFetchRef.current = last.file.id;
          setActiveId(last.file.id);
          setInspect(last);
        }
        setTab("overview");
        notify(
          "success",
          `${added.length} file${added.length === 1 ? "" : "s"} added`,
          "Ready for inspection.",
        );
      }
    },
    [activeId, notify],
  );

  useEffect(() => {
    let depth = 0;

    const hasFiles = (event: DragEvent) =>
      Boolean(event.dataTransfer?.types.includes("Files"));

    const onDragEnter = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      depth += 1;
      setDragOver(true);
    };
    const onDragOver = (event: DragEvent) => {
      if (hasFiles(event)) event.preventDefault();
    };
    const onDragLeave = () => {
      depth = Math.max(0, depth - 1);
      if (depth === 0) setDragOver(false);
    };
    const onDrop = (event: DragEvent) => {
      if (!event.dataTransfer?.files.length) return;
      event.preventDefault();
      depth = 0;
      setDragOver(false);
      void handleUpload(Array.from(event.dataTransfer.files));
    };

    window.addEventListener("dragenter", onDragEnter);
    window.addEventListener("dragover", onDragOver);
    window.addEventListener("dragleave", onDragLeave);
    window.addEventListener("drop", onDrop);
    return () => {
      window.removeEventListener("dragenter", onDragEnter);
      window.removeEventListener("dragover", onDragOver);
      window.removeEventListener("dragleave", onDragLeave);
      window.removeEventListener("drop", onDrop);
    };
  }, [handleUpload]);

  const refreshActive = useCallback(async () => {
    if (!activeId) return;
    setLoading(true);
    try {
      const data = await getFile(activeId);
      applyInspect(data);
      notify("success", "Metadata refreshed");
    } catch (caught) {
      notify(
        "error",
        "Could not refresh metadata",
        caught instanceof Error ? caught.message : "Unknown error",
      );
    } finally {
      setLoading(false);
    }
  }, [activeId, applyInspect, notify]);

  const handleDelete = async () => {
    if (!inspect) return;
    setDeleting(true);
    try {
      await deleteFile(inspect.file.id);
      const remaining = files.filter((file) => file.id !== inspect.file.id);
      setFiles(remaining);
      setPayloadMap((previous) => {
        const next = { ...previous };
        delete next[inspect.file.id];
        return next;
      });
      setConfirmDelete(false);
      notify("success", "File removed", `${inspect.file.name} was deleted.`);
      if (remaining.length > 0) {
        skipFetchRef.current = null;
        setActiveId(remaining[0].id);
      } else {
        setActiveId(null);
        setInspect(null);
      }
    } catch (caught) {
      notify(
        "error",
        "Could not delete file",
        caught instanceof Error ? caught.message : "Unknown error",
      );
    } finally {
      setDeleting(false);
    }
  };

  const selectFile = (id: string) => {
    skipFetchRef.current = null;
    setActiveId(id);
    setTab("overview");
  };

  const counts = inspect
    ? {
        metadata: inspect.metadata.tagCount,
        history: inspect.versions.length,
      }
    : {};

  return (
    <div className="app">
      <input
        ref={fileInputRef}
        type="file"
        multiple
        className="visually-hidden"
        onChange={(event) => {
          if (event.target.files) {
            void handleUpload(Array.from(event.target.files));
          }
          event.target.value = "";
        }}
      />

      <TopBar
        meta={meta}
        fileCount={files.length}
        onNewFile={() => fileInputRef.current?.click()}
      />

      <FileRail
        files={files}
        activeId={activeId}
        payloadMap={payloadMap}
        onSelect={selectFile}
        onUpload={(incoming) => void handleUpload(incoming)}
        meta={meta}
      />

      <main className="main">
        {inspect ? (
          <>
            <FileHeader
              inspect={inspect}
              onDelete={() => setConfirmDelete(true)}
              onRefresh={() => void refreshActive()}
            />
            <Tabs
              active={tab}
              onChange={setTab}
              counts={counts}
              dirty={dirty}
            />
            <div className="tab-panels">
              <div
                className="tab-panel"
                id="panel-overview"
                role="tabpanel"
                aria-labelledby="tab-overview"
                hidden={tab !== "overview"}
              >
                <OverviewTab
                  key={`overview-${inspect.file.sha256}`}
                  inspect={inspect}
                  onNavigate={setTab}
                  notify={notify}
                />
              </div>
              <div
                className="tab-panel"
                id="panel-metadata"
                role="tabpanel"
                aria-labelledby="tab-metadata"
                hidden={tab !== "metadata"}
              >
                <MetadataTab
                  key={`metadata-${inspect.file.sha256}`}
                  inspect={inspect}
                  onInspect={applyInspect}
                  notify={notify}
                  setDirty={(value) => setTabDirty("metadata", value)}
                />
              </div>
              <div
                className="tab-panel"
                id="panel-xmp"
                role="tabpanel"
                aria-labelledby="tab-xmp"
                hidden={tab !== "xmp"}
              >
                <XmpTab
                  key={`xmp-${inspect.file.sha256}`}
                  inspect={inspect}
                  onInspect={applyInspect}
                  notify={notify}
                  setDirty={(value) => setTabDirty("xmp", value)}
                />
              </div>
              <div
                className="tab-panel"
                id="panel-embed"
                role="tabpanel"
                aria-labelledby="tab-embed"
                hidden={tab !== "embed"}
              >
                <EmbedTab
                  key={`embed-${inspect.file.sha256}`}
                  inspect={inspect}
                  onInspect={applyInspect}
                  notify={notify}
                  setDirty={(value) => setTabDirty("embed", value)}
                />
              </div>
              <div
                className="tab-panel"
                id="panel-history"
                role="tabpanel"
                aria-labelledby="tab-history"
                hidden={tab !== "history"}
              >
                <HistoryTab
                  key={`history-${inspect.file.sha256}`}
                  inspect={inspect}
                  onInspect={applyInspect}
                  notify={notify}
                />
              </div>
            </div>
          </>
        ) : loading ? (
          <LoadingState />
        ) : error ? (
          <ErrorState message={error} onRetry={() => void refreshActive()} />
        ) : (
          <EmptyState
            onBrowse={() => fileInputRef.current?.click()}
            onDropFiles={(incoming) => void handleUpload(incoming)}
            meta={meta}
          />
        )}
      </main>

      <ToastStack
        toasts={toasts}
        onDismiss={(id) =>
          setToasts((previous) => previous.filter((toast) => toast.id !== id))
        }
      />

      <ConfirmDialog
        open={confirmDelete}
        title="Delete this file?"
        message={
          inspect
            ? `${inspect.file.name} (${formatBytes(inspect.file.size)}) and all of its session versions will be removed. This cannot be undone.`
            : ""
        }
        confirmLabel="Delete file"
        danger
        busy={deleting}
        onConfirm={() => void handleDelete()}
        onCancel={() => setConfirmDelete(false)}
      />

      {uploading ? (
        <div className="upload-bar" role="status" aria-label="Uploading files">
          <span />
        </div>
      ) : null}

      {dragOver ? (
        <div className="drop-overlay">
          <div className="drop-overlay-card">
            <Icon name="upload" size={32} />
            <strong>Drop to add files</strong>
            <span className="mono">
              JPEG · PNG · PDF · DOCX · ODT · SVG
            </span>
          </div>
        </div>
      ) : null}
    </div>
  );
}
