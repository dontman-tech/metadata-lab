import { useEffect, useMemo, useState } from "react";
import { updateOfficeProps, updateTags } from "../lib/api";
import {
  classNames,
  formatValue,
  groupTone,
  humanLabel,
  isListValue,
  sameValue,
  tagParts,
} from "../lib/format";
import { useSaveShortcut } from "../lib/hooks";
import type { Inspect, Tag, TagGroup, TagValue } from "../lib/types";
import { Icon } from "./Icon";
import { Modal } from "./Modal";

const PRIMARY_FIELDS = [
  "title",
  "subject",
  "creator",
  "description",
  "keywords",
  "category",
  "lastModifiedBy",
  "revision",
];
const APP_FIELDS = ["company", "manager"];
const ADVANCED_FIELDS = [
  "contentStatus",
  "identifier",
  "language",
  "created",
  "modified",
  "initialCreator",
  "generator",
  "creationDate",
  "date",
  "editingCycles",
  "editingDuration",
];

const TAG_SUGGESTIONS = [
  "EXIF:Artist",
  "EXIF:Copyright",
  "EXIF:ImageDescription",
  "EXIF:Software",
  "XMP:Label",
  "XMP:Rating",
  "XMP-dc:Title",
  "XMP-dc:Description",
  "XMP-dc:Subject",
  "IPTC:Keywords",
  "IPTC:Caption-Abstract",
  "PDF:Keywords",
  "PDF:Title",
  "PNG:Comment",
];

function officeInitialCore(inspect: Inspect): Record<string, string> {
  const merged = {
    ...(inspect.office?.core ?? {}),
    ...(inspect.office?.app ?? {}),
  };
  const result: Record<string, string> = {};
  for (const [key, value] of Object.entries(merged)) {
    if (typeof value === "string") result[key] = value;
    else if (Array.isArray(value)) result[key] = value.join(", ");
  }
  return result;
}

interface CustomRow {
  key: string;
  value: string;
  original?: string;
}

function initialCustomRows(inspect: Inspect): CustomRow[] {
  return Object.entries(inspect.office?.custom ?? {})
    .filter(([key]) => !key.startsWith("MetaForge."))
    .map(([key, value]) => ({ key, value, original: key }));
}

function ValueDisplay({ tag, value }: { tag: Tag; value: TagValue }) {
  const [expanded, setExpanded] = useState(false);

  if (isListValue(value)) {
    return (
      <div className="value-chips">
        {value.length === 0 ? <em className="dim">empty</em> : null}
        {value.map((item) => (
          <span className="value-chip static" key={item}>
            {item}
          </span>
        ))}
      </div>
    );
  }

  const text = formatValue(value);
  if (tag.binary) {
    return <span className="binary-badge mono">{text}</span>;
  }
  if (!text) return <em className="dim">empty</em>;
  if (text.length > 140 && !expanded) {
    return (
      <span className="value-long">
        <span className="value-clamped">{text}</span>
        <button
          type="button"
          className="link-button mono"
          onClick={() => setExpanded(true)}
        >
          show more
        </button>
      </span>
    );
  }
  return (
    <span className="value-text">
      {text}
      {expanded ? (
        <button
          type="button"
          className="link-button mono"
          onClick={() => setExpanded(false)}
        >
          show less
        </button>
      ) : null}
    </span>
  );
}

function ChipEditor({
  values,
  onChange,
}: {
  values: string[];
  onChange: (values: string[]) => void;
}) {
  const [input, setInput] = useState("");

  const add = () => {
    const value = input.trim();
    if (!value) return;
    if (!values.includes(value)) onChange([...values, value]);
    setInput("");
  };

  return (
    <div className="chip-editor">
      {values.map((value) => (
        <span className="value-chip" key={value}>
          {value}
          <button
            type="button"
            onClick={() => onChange(values.filter((item) => item !== value))}
            aria-label={`Remove ${value}`}
          >
            <Icon name="x" size={10} />
          </button>
        </span>
      ))}
      <input
        className="chip-input mono"
        value={input}
        onChange={(event) => setInput(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter") {
            event.preventDefault();
            add();
          }
          if (event.key === "Escape") setInput("");
        }}
        placeholder="Add value…"
        aria-label="Add list value"
      />
    </div>
  );
}

function TagEditor({
  tag,
  value,
  onCommit,
  onCancel,
}: {
  tag: Tag;
  value: TagValue;
  onCommit: (value: TagValue) => void;
  onCancel: () => void;
}) {
  const [local, setLocal] = useState<TagValue>(value);

  useEffect(() => {
    setLocal(value);
  }, [value]);

  if (isListValue(value)) {
    return (
      <div className="tag-editor">
        <ChipEditor values={value} onChange={onCommit} />
        <button type="button" className="btn btn-ghost btn-xs" onClick={onCancel}>
          Done
        </button>
      </div>
    );
  }

  if (tag.kind === "bool") {
    return (
      <div className="tag-editor">
        <select
          className="input input-sm"
          value={String(value)}
          onChange={(event) => {
            onCommit(event.target.value === "true");
            onCancel();
          }}
        >
          <option value="true">true</option>
          <option value="false">false</option>
        </select>
      </div>
    );
  }

  const text = local === null ? "" : String(local);
  const long = text.length > 80 || text.includes("\n");

  return (
    <div className="tag-editor">
      {long ? (
        <textarea
          className="input input-sm tag-textarea"
          value={text}
          onChange={(event) => setLocal(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
              event.preventDefault();
              onCommit(text);
            }
          }}
          rows={3}
          autoFocus
        />
      ) : (
        <input
          className="input input-sm"
          value={text}
          onChange={(event) => setLocal(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              onCommit(text);
            }
            if (event.key === "Escape") onCancel();
          }}
          autoFocus
        />
      )}
      <button
        type="button"
        className="icon-btn icon-btn-sm"
        onClick={() => onCommit(text)}
        aria-label="Save value"
      >
        <Icon name="check" size={14} />
      </button>
      <button
        type="button"
        className="icon-btn icon-btn-sm"
        onClick={onCancel}
        aria-label="Cancel editing"
      >
        <Icon name="x" size={14} />
      </button>
    </div>
  );
}

function TagRow({
  tag,
  value,
  dirty,
  deleted,
  onCommit,
  onDelete,
  onUndo,
}: {
  tag: Tag;
  value: TagValue;
  dirty: boolean;
  deleted: boolean;
  onCommit: (value: TagValue) => void;
  onDelete: () => void;
  onUndo: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const parts = tagParts(tag.tag);

  return (
    <div
      className={classNames(
        "tag-row",
        dirty && "is-dirty",
        deleted && "is-deleted",
        !tag.editable && "is-readonly",
      )}
    >
      <div className="tag-ident">
        <span className="tag-name mono">{parts.name}</span>
        <span className="tag-group-label mono">{parts.group}</span>
      </div>

      <div className="tag-value">
        {deleted ? (
          <span className="deleted-note mono">will be removed</span>
        ) : editing ? (
          <TagEditor
            tag={tag}
            value={value}
            onCommit={(next) => {
              onCommit(next);
              if (!isListValue(next)) setEditing(false);
            }}
            onCancel={() => setEditing(false)}
          />
        ) : (
          <ValueDisplay tag={tag} value={value} />
        )}
      </div>

      <div className="tag-actions">
        {dirty || deleted ? (
          <button
            type="button"
            className="icon-btn icon-btn-sm"
            onClick={onUndo}
            title="Undo change"
            aria-label="Undo change"
          >
            <Icon name="undo" size={14} />
          </button>
        ) : null}
        {tag.editable && !deleted ? (
          <button
            type="button"
            className="icon-btn icon-btn-sm"
            onClick={() => setEditing((value) => !value)}
            title="Edit value"
            aria-label="Edit value"
          >
            <Icon name="pencil" size={13} />
          </button>
        ) : null}
        {tag.editable && !deleted ? (
          <button
            type="button"
            className="icon-btn icon-btn-sm is-danger"
            onClick={onDelete}
            title="Delete tag"
            aria-label="Delete tag"
          >
            <Icon name="trash" size={13} />
          </button>
        ) : null}
        <button
          type="button"
          className="icon-btn icon-btn-sm"
          onClick={() => navigator.clipboard?.writeText(formatValue(value))}
          title="Copy value"
          aria-label="Copy value"
        >
          <Icon name="copy" size={13} />
        </button>
        {!tag.editable ? (
          <span
            className="tag-lock"
            title={tag.readOnlyReason ?? "Read-only"}
            aria-label={tag.readOnlyReason ?? "Read-only"}
          >
            <Icon name="lock" size={12} />
          </span>
        ) : null}
      </div>
    </div>
  );
}

function OfficeField({
  name,
  value,
  onChange,
  multiline = false,
  hint,
}: {
  name: string;
  value: string;
  onChange: (value: string) => void;
  multiline?: boolean;
  hint?: string;
}) {
  return (
    <label className={classNames("field", multiline && "field-wide")}>
      <span className="field-label mono">{humanLabel(name)}</span>
      {multiline ? (
        <textarea
          className="input"
          rows={3}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      ) : (
        <input
          className="input"
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
      {hint ? <span className="field-hint mono">{hint}</span> : null}
    </label>
  );
}

function AddTagModal({
  open,
  onClose,
  onAdd,
}: {
  open: boolean;
  onClose: () => void;
  onAdd: (tag: string, value: TagValue) => void;
}) {
  const [tag, setTag] = useState("EXIF:Artist");
  const [value, setValue] = useState("");
  const [asList, setAsList] = useState(false);
  const [error, setError] = useState("");

  const submit = () => {
    const trimmed = tag.trim();
    if (!/^[A-Za-z0-9_-]+:[A-Za-z0-9_-]+$/.test(trimmed)) {
      setError("Use Group:Tag syntax, for example EXIF:Artist.");
      return;
    }
    onAdd(
      trimmed,
      asList
        ? value
            .split(",")
            .map((item) => item.trim())
            .filter(Boolean)
        : value,
    );
    setValue("");
    setError("");
    onClose();
  };

  return (
    <Modal
      open={open}
      title="Add a metadata tag"
      eyebrow="New tag"
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary" onClick={submit}>
            Add tag
          </button>
        </>
      }
    >
      <div className="form-stack">
        <label className="field">
          <span className="field-label mono">Tag</span>
          <input
            className="input mono"
            value={tag}
            onChange={(event) => {
              setTag(event.target.value);
              setError("");
            }}
            list="tag-suggestions"
            placeholder="Group:Tag"
          />
          <datalist id="tag-suggestions">
            {TAG_SUGGESTIONS.map((suggestion) => (
              <option value={suggestion} key={suggestion} />
            ))}
          </datalist>
          {error ? <span className="field-error">{error}</span> : null}
        </label>

        <div className="suggestion-row">
          {TAG_SUGGESTIONS.slice(0, 6).map((suggestion) => (
            <button
              type="button"
              className="suggestion-chip mono"
              key={suggestion}
              onClick={() => setTag(suggestion)}
            >
              {suggestion}
            </button>
          ))}
        </div>

        <label className="field">
          <span className="field-label mono">Value</span>
          <textarea
            className="input"
            rows={3}
            value={value}
            onChange={(event) => setValue(event.target.value)}
            placeholder={asList ? "alpha, beta, gamma" : "Tag value"}
          />
        </label>

        <label className="checkbox-row">
          <input
            type="checkbox"
            checked={asList}
            onChange={(event) => setAsList(event.target.checked)}
          />
          <span>Multiple values (comma separated)</span>
        </label>
        <p className="form-hint mono">
          Tags are written with ExifTool. Use the exact group prefix reported by
          the file, e.g. IFD0, XMP-dc, IPTC or PDF.
        </p>
      </div>
    </Modal>
  );
}

export function MetadataTab({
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
  const initialCore = useMemo(() => officeInitialCore(inspect), [inspect]);
  const initialRows = useMemo(() => initialCustomRows(inspect), [inspect]);
  const initialByKey = useMemo(
    () => new Map(initialRows.map((row) => [row.key, row.value])),
    [initialRows],
  );

  const [drafts, setDrafts] = useState<Record<string, TagValue>>({});
  const [deletes, setDeletes] = useState<Set<string>>(new Set());
  const [query, setQuery] = useState("");
  const [groupFilter, setGroupFilter] = useState("all");
  const [editableOnly, setEditableOnly] = useState(false);
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const [showAdd, setShowAdd] = useState(false);
  const [busy, setBusy] = useState(false);
  const [officeCore, setOfficeCore] = useState<Record<string, string>>(initialCore);
  const [customRows, setCustomRows] = useState<CustomRow[]>(initialRows);
  const [deletedCustom, setDeletedCustom] = useState<Set<string>>(new Set());
  const [showAdvanced, setShowAdvanced] = useState(false);

  const allTags = useMemo(
    () => inspect.metadata.groups.flatMap((group) => group.tags),
    [inspect],
  );
  const tagMap = useMemo(
    () => new Map(allTags.map((tag) => [tag.tag, tag])),
    [allTags],
  );

  const tagsDirty = Object.keys(drafts).length > 0 || deletes.size > 0;
  const officeDirty = useMemo(() => {
    const coreChanged = Object.entries(officeCore).some(
      ([key, value]) => value !== (initialCore[key] ?? ""),
    );
    const rowsChanged =
      deletedCustom.size > 0 ||
      customRows.some((row) =>
        row.original
          ? row.value !== (initialByKey.get(row.original) ?? "")
          : Boolean(row.key.trim()),
      );
    return coreChanged || rowsChanged;
  }, [officeCore, initialCore, customRows, deletedCustom, initialByKey]);

  const dirty = tagsDirty || (inspect.capabilities.officeProps && officeDirty);

  useEffect(() => {
    setDirty(dirty);
  }, [dirty, setDirty]);

  const groupOptions = useMemo(
    () =>
      inspect.metadata.groups.map((group) => ({
        name: group.name,
        count: group.tags.length,
      })),
    [inspect],
  );

  const filteredGroups = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const result: TagGroup[] = [];
    for (const group of inspect.metadata.groups) {
      if (groupFilter !== "all" && group.name !== groupFilter) continue;
      const tags = group.tags.filter((tag) => {
        if (editableOnly && !tag.editable) return false;
        if (!needle) return true;
        return (
          tag.tag.toLowerCase().includes(needle) ||
          formatValue(tag.value).toLowerCase().includes(needle)
        );
      });
      if (tags.length) result.push({ ...group, tags });
    }
    return result;
  }, [inspect, groupFilter, editableOnly, query]);

  const newTags = useMemo(
    () =>
      Object.keys(drafts)
        .filter((tag) => !tagMap.has(tag))
        .filter((tag) => {
          if (groupFilter !== "all" && tagParts(tag).group !== groupFilter) {
            return false;
          }
          if (!query.trim()) return true;
          return (
            tag.toLowerCase().includes(query.trim().toLowerCase()) ||
            formatValue(drafts[tag]).toLowerCase().includes(query.trim().toLowerCase())
          );
        }),
    [drafts, tagMap, groupFilter, query],
  );

  const setTagValue = (tag: Tag, value: TagValue) => {
    setDrafts((previous) => {
      const next = { ...previous };
      if (sameValue(value, tag.value)) delete next[tag.tag];
      else next[tag.tag] = value;
      return next;
    });
    setDeletes((previous) => {
      if (!previous.has(tag.tag)) return previous;
      const next = new Set(previous);
      next.delete(tag.tag);
      return next;
    });
  };

  const deleteTag = (tag: Tag) => {
    setDeletes((previous) => {
      const next = new Set(previous);
      next.add(tag.tag);
      return next;
    });
    setDrafts((previous) => {
      const next = { ...previous };
      delete next[tag.tag];
      return next;
    });
  };

  const undoTag = (tag: Tag) => {
    setDrafts((previous) => {
      const next = { ...previous };
      delete next[tag.tag];
      return next;
    });
    setDeletes((previous) => {
      const next = new Set(previous);
      next.delete(tag.tag);
      return next;
    });
  };

  const discard = () => {
    setDrafts({});
    setDeletes(new Set());
    setOfficeCore(initialCore);
    setCustomRows(initialRows);
    setDeletedCustom(new Set());
  };

  const applyTags = async () => {
    if (busy || !tagsDirty) return;
    setBusy(true);
    try {
      const sets = Object.entries(drafts).map(([tag, value]) => ({
        tag,
        value,
      }));
      const data = await updateTags(inspect.file.id, {
        sets,
        delete: Array.from(deletes),
      });
      onInspect(data);
      notify(
        "success",
        "Metadata saved",
        `${sets.length + deletes.size} change${sets.length + deletes.size === 1 ? "" : "s"} committed.`,
      );
    } catch (error) {
      notify(
        "error",
        "Could not save metadata",
        error instanceof Error ? error.message : "Unknown error",
      );
    } finally {
      setBusy(false);
    }
  };

  const applyOffice = async () => {
    if (busy || !inspect.office) return;
    const coreUpdates: Record<string, string | null> = {};
    for (const [key, value] of Object.entries(officeCore)) {
      if (value !== (initialCore[key] ?? "")) coreUpdates[key] = value;
    }
    const customUpdates: Record<string, string | null> = {};
    for (const key of deletedCustom) customUpdates[key] = null;
    for (const row of customRows) {
      const key = row.key.trim();
      if (!key) continue;
      if (key.toLowerCase().startsWith("metaforge.")) {
        notify(
          "error",
          "Reserved property name",
          "MetaForge.* properties are managed by the Embed tab.",
        );
        return;
      }
      const before = row.original
        ? (initialByKey.get(row.original) ?? "")
        : undefined;
      if (before !== row.value) customUpdates[key] = row.value;
    }
    if (
      Object.keys(coreUpdates).length === 0 &&
      Object.keys(customUpdates).length === 0
    ) {
      return;
    }
    setBusy(true);
    try {
      const data = await updateOfficeProps(inspect.file.id, {
        core: coreUpdates,
        custom: customUpdates,
      });
      onInspect(data);
      notify("success", "Document properties saved");
    } catch (error) {
      notify(
        "error",
        "Could not save document properties",
        error instanceof Error ? error.message : "Unknown error",
      );
    } finally {
      setBusy(false);
    }
  };

  const apply = () => {
    if (inspect.capabilities.officeProps) {
      void applyOffice();
    } else {
      void applyTags();
    }
  };

  useSaveShortcut(apply, dirty);

  const changeCount = (() => {
    if (inspect.capabilities.officeProps) {
      let count = Object.entries(officeCore).filter(
        ([key, value]) => value !== (initialCore[key] ?? ""),
      ).length;
      count += deletedCustom.size;
      count += customRows.filter((row) =>
        row.original
          ? row.value !== (initialByKey.get(row.original) ?? "")
          : Boolean(row.key.trim()),
      ).length;
      return count;
    }
    return Object.keys(drafts).length + deletes.size;
  })();

  const available = new Set(inspect.office?.editableCore ?? []);
  const primaryFields = PRIMARY_FIELDS.filter((key) => available.has(key));
  const appFields = APP_FIELDS.filter((key) => available.has(key));
  const advancedFields = ADVANCED_FIELDS.filter((key) => available.has(key));

  const updateCustomRow = (
    index: number,
    field: "key" | "value",
    value: string,
  ) => {
    setCustomRows((previous) =>
      previous.map((row, rowIndex) =>
        rowIndex === index ? { ...row, [field]: value } : row,
      ),
    );
  };

  const removeCustomRow = (index: number) => {
    setCustomRows((previous) => {
      const row = previous[index];
      if (row?.original) {
        setDeletedCustom((deleted) => new Set(deleted).add(row.original as string));
      }
      return previous.filter((_, rowIndex) => rowIndex !== index);
    });
  };

  return (
    <div className="tab-body metadata">
      <div className="meta-toolbar">
        <div className="meta-toolbar-left">
          <label className="search-field">
            <Icon name="search" size={15} />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search tags or values"
              aria-label="Search tags"
            />
            {query ? (
              <button
                type="button"
                className="search-clear"
                onClick={() => setQuery("")}
                aria-label="Clear search"
              >
                <Icon name="x" size={12} />
              </button>
            ) : null}
          </label>
          <div className="group-chips">
            <button
              type="button"
              className={classNames("group-chip", groupFilter === "all" && "is-active")}
              onClick={() => setGroupFilter("all")}
            >
              All
              <span className="mono">{inspect.metadata.tagCount}</span>
            </button>
            {groupOptions.map((group) => (
              <button
                type="button"
                className={classNames(
                  "group-chip",
                  groupFilter === group.name && "is-active",
                )}
                key={group.name}
                onClick={() => setGroupFilter(group.name)}
              >
                {group.name}
                <span className="mono">{group.count}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="meta-toolbar-right">
          <label className="checkbox-row compact">
            <input
              type="checkbox"
              checked={editableOnly}
              onChange={(event) => setEditableOnly(event.target.checked)}
            />
            <span>Editable only</span>
          </label>
          {!inspect.capabilities.officeProps ? (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => setShowAdd(true)}
            >
              <Icon name="plus" size={14} />
              Add tag
            </button>
          ) : null}
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={discard}
            disabled={!dirty || busy}
          >
            Discard
          </button>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={apply}
            disabled={!dirty || busy}
          >
            {busy ? "Saving…" : `Apply${changeCount ? ` (${changeCount})` : ""}`}
          </button>
        </div>
      </div>

      {inspect.capabilities.officeProps ? (
        <section className="panel office-panel">
          <div className="panel-head">
            <span className="eyebrow">Document properties</span>
            <span className="mono dim">
              {inspect.capabilities.tags.engine === "office"
                ? "NATIVE PROPERTIES"
                : "READ-ONLY"}
            </span>
          </div>
          <p className="panel-note">
            These values are written to{" "}
            <span className="mono">
              {inspect.file.family === "ooxml"
                ? "docProps/core.xml and docProps/app.xml"
                : "meta.xml"}
            </span>
            . ExifTool reads these files but cannot write them, so MetaForge
            updates the package parts directly.
          </p>

          <div className="field-grid">
            {primaryFields.map((key) => (
              <OfficeField
                key={key}
                name={key}
                value={officeCore[key] ?? ""}
                onChange={(value) =>
                  setOfficeCore((previous) => ({ ...previous, [key]: value }))
                }
                multiline={key === "description"}
                hint={key === "keywords" ? "comma separated" : undefined}
              />
            ))}
            {appFields.map((key) => (
              <OfficeField
                key={key}
                name={key}
                value={officeCore[key] ?? ""}
                onChange={(value) =>
                  setOfficeCore((previous) => ({ ...previous, [key]: value }))
                }
              />
            ))}
          </div>

          {advancedFields.length ? (
            <div className="advanced-block">
              <button
                type="button"
                className="advanced-toggle mono"
                onClick={() => setShowAdvanced((value) => !value)}
                aria-expanded={showAdvanced}
              >
                <Icon
                  name="chevron"
                  size={13}
                  className={classNames("chevron", showAdvanced && "is-open")}
                />
                Advanced properties
                <span className="dim">({advancedFields.length})</span>
              </button>
              {showAdvanced ? (
                <div className="field-grid">
                  {advancedFields.map((key) => (
                    <OfficeField
                      key={key}
                      name={key}
                      value={officeCore[key] ?? ""}
                      onChange={(value) =>
                        setOfficeCore((previous) => ({
                          ...previous,
                          [key]: value,
                        }))
                      }
                    />
                  ))}
                </div>
              ) : null}
            </div>
          ) : null}

          <div className="custom-props">
            <div className="custom-head">
              <span className="eyebrow">Custom properties</span>
              <span className="mono dim">{customRows.length}</span>
            </div>
            {customRows.length === 0 ? (
              <p className="form-hint mono">
                No additional custom properties. Payload keys are managed from the
                Embed Payload tab.
              </p>
            ) : null}
            {customRows.map((row, index) => (
              <div className="custom-row" key={row.original ?? `new-${index}`}>
                {row.original ? (
                  <span className="custom-key mono" title={row.key}>
                    {row.key}
                  </span>
                ) : (
                  <input
                    className="input input-sm mono custom-key-input"
                    value={row.key}
                    onChange={(event) =>
                      updateCustomRow(index, "key", event.target.value)
                    }
                    placeholder="Property name"
                  />
                )}
                <input
                  className="input input-sm custom-value-input"
                  value={row.value}
                  onChange={(event) =>
                    updateCustomRow(index, "value", event.target.value)
                  }
                  placeholder="Value"
                />
                <button
                  type="button"
                  className="icon-btn icon-btn-sm is-danger"
                  onClick={() => removeCustomRow(index)}
                  aria-label="Remove custom property"
                >
                  <Icon name="trash" size={13} />
                </button>
              </div>
            ))}
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() =>
                setCustomRows((previous) => [
                  ...previous,
                  { key: "", value: "" },
                ])
              }
            >
              <Icon name="plus" size={14} />
              Add custom property
            </button>
          </div>
        </section>
      ) : null}

      {inspect.capabilities.officeProps ? (
        <div className="notice">
          <Icon name="alert" size={15} />
          <span>
            The tag table below is read-only for Office and OpenDocument files.
            Edit the document properties above instead.
          </span>
        </div>
      ) : null}

      {newTags.length ? (
        <section className="tag-group is-pending">
          <div className="tag-group-head static">
            <span className="group-dot tone-lime" />
            <span className="tag-group-name mono">PENDING TAGS</span>
            <span className="tag-group-count mono">{newTags.length}</span>
          </div>
          <div className="tag-rows">
            {newTags.map((tag) => {
              const parts = tagParts(tag);
              return (
                <TagRow
                  key={tag}
                  tag={{
                    tag,
                    name: parts.name,
                    value: null,
                    kind: "string",
                    editable: true,
                    readOnlyReason: null,
                    binary: false,
                  }}
                  value={drafts[tag]}
                  dirty
                  deleted={false}
                  onCommit={(value) =>
                    setDrafts((previous) => ({ ...previous, [tag]: value }))
                  }
                  onDelete={() => undoTag({
                    tag,
                    name: parts.name,
                    value: null,
                    kind: "string",
                    editable: true,
                    readOnlyReason: null,
                    binary: false,
                  })}
                  onUndo={() => undoTag({
                    tag,
                    name: parts.name,
                    value: null,
                    kind: "string",
                    editable: true,
                    readOnlyReason: null,
                    binary: false,
                  })}
                />
              );
            })}
          </div>
        </section>
      ) : null}

      {filteredGroups.length === 0 ? (
        <div className="empty-panel">
          <Icon name="search" size={22} />
          <h3>No tags match this filter</h3>
          <p className="mono dim">
            {inspect.metadata.tagCount === 0
              ? "This file reports no metadata tags yet. Use Add tag to create one."
              : "Try a different search, group, or turn off Editable only."}
          </p>
        </div>
      ) : (
        filteredGroups.map((group, index) => {
          const isCollapsed = collapsed.has(group.name);
          return (
            <section
              className="tag-group"
              key={group.name}
              style={{ animationDelay: `${Math.min(index, 8) * 18}ms` }}
            >
              <button
                type="button"
                className="tag-group-head"
                onClick={() =>
                  setCollapsed((previous) => {
                    const next = new Set(previous);
                    if (next.has(group.name)) next.delete(group.name);
                    else next.add(group.name);
                    return next;
                  })
                }
                aria-expanded={!isCollapsed}
              >
                <span className={classNames("group-dot", groupTone(group.name))} />
                <span className="tag-group-name mono">{group.name}</span>
                <span className="tag-group-count mono">{group.tags.length}</span>
                <Icon
                  name="chevron"
                  size={14}
                  className={classNames("chevron", !isCollapsed && "is-open")}
                />
              </button>
              {!isCollapsed ? (
                <div className="tag-rows">
                  {group.tags.map((tag) => (
                    <TagRow
                      key={tag.tag}
                      tag={tag}
                      value={
                        tag.tag in drafts ? drafts[tag.tag] : tag.value
                      }
                      dirty={tag.tag in drafts || deletes.has(tag.tag)}
                      deleted={deletes.has(tag.tag)}
                      onCommit={(value) => setTagValue(tag, value)}
                      onDelete={() => deleteTag(tag)}
                      onUndo={() => undoTag(tag)}
                    />
                  ))}
                </div>
              ) : null}
            </section>
          );
        })
      )}

      <AddTagModal
        open={showAdd}
        onClose={() => setShowAdd(false)}
        onAdd={(tag, value) => {
          const existing = tagMap.get(tag);
          if (existing) setTagValue(existing, value);
          else setDrafts((previous) => ({ ...previous, [tag]: value }));
        }}
      />
    </div>
  );
}
