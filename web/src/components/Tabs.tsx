import type { Tab } from "../lib/types";
import { classNames } from "../lib/format";

const TABS: { id: Tab; label: string; short: string; index: string }[] = [
  { id: "overview", label: "Overview", short: "Overview", index: "01" },
  { id: "metadata", label: "Metadata", short: "Metadata", index: "02" },
  { id: "xmp", label: "XMP Packet", short: "XMP", index: "03" },
  { id: "embed", label: "Embed Payload", short: "Embed", index: "04" },
  { id: "history", label: "History", short: "History", index: "05" },
];

export function Tabs({
  active,
  onChange,
  counts,
  dirty,
}: {
  active: Tab;
  onChange: (tab: Tab) => void;
  counts: Partial<Record<Tab, number>>;
  dirty: Partial<Record<Tab, boolean>>;
}) {
  const onKeyDown = (
    event: React.KeyboardEvent<HTMLButtonElement>,
    index: number,
  ) => {
    if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(event.key)) {
      return;
    }
    event.preventDefault();
    let next = index;
    if (event.key === "ArrowRight") next = (index + 1) % TABS.length;
    if (event.key === "ArrowLeft") next = (index - 1 + TABS.length) % TABS.length;
    if (event.key === "Home") next = 0;
    if (event.key === "End") next = TABS.length - 1;
    onChange(TABS[next].id);
    requestAnimationFrame(() =>
      document.getElementById(`tab-${TABS[next].id}`)?.focus(),
    );
  };

  return (
    <div className="tabs" role="tablist" aria-label="File views">
      {TABS.map((tab, index) => {
        const isActive = tab.id === active;
        return (
          <button
            key={tab.id}
            id={`tab-${tab.id}`}
            type="button"
            role="tab"
            aria-label={tab.label}
            aria-selected={isActive}
            aria-controls={`panel-${tab.id}`}
            tabIndex={isActive ? 0 : -1}
            className={classNames("tab", isActive && "is-active")}
            onClick={() => onChange(tab.id)}
            onKeyDown={(event) => onKeyDown(event, index)}
          >
            <span className="tab-index mono">{tab.index}</span>
            <span className="tab-label">
              <span className="tab-label-full">{tab.label}</span>
              <span className="tab-label-short">{tab.short}</span>
            </span>
            {counts[tab.id] !== undefined ? (
              <span className="tab-count mono">{counts[tab.id]}</span>
            ) : null}
            {dirty[tab.id] ? (
              <span className="tab-dirty" title="Unsaved changes" />
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
