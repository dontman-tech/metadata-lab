import type { TagValue } from "./types";

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const index = Math.min(
    units.length - 1,
    Math.floor(Math.log(bytes) / Math.log(1024)),
  );
  const value = bytes / 1024 ** index;
  return `${value >= 10 || index === 0 ? value.toFixed(0) : value.toFixed(1)} ${units[index]}`;
}

export function formatDate(iso: string | undefined | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function shortHash(hash: string, length = 12): string {
  if (!hash) return "—";
  return hash.slice(0, length);
}

export function formatValue(value: TagValue): string {
  if (value === null || value === undefined) return "—";
  if (Array.isArray(value)) return value.join(", ");
  if (typeof value === "boolean") return value ? "true" : "false";
  return String(value);
}

export function isListValue(value: TagValue): value is string[] {
  return Array.isArray(value);
}

export function isBinaryValue(value: TagValue): boolean {
  return typeof value === "string" && value.startsWith("(Binary data");
}

export function sameValue(a: TagValue, b: TagValue): boolean {
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((item, index) => item === b[index]);
  }
  return a === b;
}

export function classNames(
  ...values: (string | false | null | undefined)[]
): string {
  return values.filter(Boolean).join(" ");
}

export async function copyText(text: string): Promise<void> {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
}

export function familyTone(family: string): string {
  switch (family) {
    case "image":
      return "tone-cyan";
    case "pdf":
      return "tone-amber";
    case "svg":
      return "tone-violet";
    case "ooxml":
      return "tone-lime";
    case "odf":
      return "tone-teal";
    default:
      return "tone-dim";
  }
}

export function groupTone(group: string): string {
  if (group === "EXIF" || group.startsWith("IFD") || group === "ExifIFD" || group === "GPS") {
    return "tone-amber";
  }
  if (group === "IPTC") return "tone-cyan";
  if (group.startsWith("XMP")) return "tone-lime";
  if (group === "PDF") return "tone-violet";
  if (group === "Custom") return "tone-teal";
  if (group === "File") return "tone-dim";
  return "tone-dim";
}

export function tagParts(tag: string): { group: string; name: string } {
  const index = tag.indexOf(":");
  if (index === -1) return { group: "", name: tag };
  return { group: tag.slice(0, index), name: tag.slice(index + 1) };
}

export function humanLabel(key: string): string {
  return key
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/^./, (character) => character.toUpperCase());
}
