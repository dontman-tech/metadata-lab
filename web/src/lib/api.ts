import type {
  AppMeta,
  FileSummary,
  Inspect,
  PayloadForm,
  TagValue,
} from "./types";

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

function errorMessage(body: unknown, fallback: string): string {
  if (!body || typeof body !== "object") return fallback;
  const detail = (body as { detail?: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object") {
    const message = (detail as { message?: unknown }).message;
    if (typeof message === "string") return message;
  }
  return fallback;
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    throw new ApiError(
      errorMessage(body, `Request failed with status ${response.status}`),
      response.status,
      body,
    );
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export function getMeta(): Promise<AppMeta> {
  return request<AppMeta>("/api/meta");
}

export function listFiles(): Promise<{ files: FileSummary[] }> {
  return request<{ files: FileSummary[] }>("/api/files");
}

export function uploadFile(file: File): Promise<Inspect> {
  const body = new FormData();
  body.append("file", file);
  return request<Inspect>("/api/files", { method: "POST", body });
}

export function getFile(id: string): Promise<Inspect> {
  return request<Inspect>(`/api/files/${id}`);
}

export function deleteFile(id: string): Promise<{ ok: boolean }> {
  return request<{ ok: boolean }>(`/api/files/${id}`, { method: "DELETE" });
}

export function updateTags(
  id: string,
  payload: { sets: { tag: string; value: TagValue }[]; delete: string[] },
): Promise<Inspect> {
  return request<Inspect>(`/api/files/${id}/tags`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function updateXmp(id: string, packet: string): Promise<Inspect> {
  return request<Inspect>(`/api/files/${id}/xmp`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ packet }),
  });
}

export interface PayloadSubmission {
  id?: string;
  prompt?: string;
  code?: string;
  codeLanguage?: string;
  notes?: string;
  title?: string;
  author?: string;
  model?: string;
  tags?: string[];
  custom?: { key: string; value: string }[];
  createdAt?: string;
}

export function embedPayload(
  id: string,
  body: { payload?: PayloadSubmission; mirror: boolean; remove?: boolean },
): Promise<Inspect> {
  return request<Inspect>(`/api/files/${id}/payload`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function updateOfficeProps(
  id: string,
  body: {
    core: Record<string, string | null>;
    custom: Record<string, string | null>;
  },
): Promise<Inspect> {
  return request<Inspect>(`/api/files/${id}/office-props`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function revertFile(id: string, version: number): Promise<Inspect> {
  return request<Inspect>(`/api/files/${id}/revert`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ version }),
  });
}

export function validateXmp(packet: string): Promise<{
  valid: boolean;
  error: string | null;
  position: { line: number; column: number } | null;
}> {
  return request("/api/xmp/validate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ packet }),
  });
}

export function formatXmp(packet: string): Promise<{ packet: string }> {
  return request("/api/xmp/format", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ packet }),
  });
}

export function repairXmp(packet: string): Promise<{
  valid: boolean;
  packet: string | null;
  changes: string[];
  error: string | null;
  position: { line: number; column: number } | null;
}> {
  return request("/api/xmp/repair", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ packet }),
  });
}

export function downloadUrl(id: string, version?: number): string {
  return version === undefined
    ? `/api/files/${id}/download`
    : `/api/files/${id}/download?version=${version}`;
}

export function previewUrl(id: string, cacheKey?: string): string {
  return `/api/files/${id}/preview${cacheKey ? `?v=${cacheKey}` : ""}`;
}

export function sidecarUrl(id: string): string {
  return `/api/files/${id}/xmp-sidecar`;
}

export interface PayloadFormSource {
  id?: string;
  prompt?: string;
  code?: string;
  codeLanguage?: string;
  notes?: string;
  title?: string;
  author?: string;
  model?: string;
  tags?: string[];
  custom?: { key: string; value: string }[];
  createdAt?: string;
}

export function emptyForm(): PayloadForm {
  return {
    id: "",
    prompt: "",
    code: "",
    codeLanguage: "",
    notes: "",
    title: "",
    author: "",
    model: "",
    tags: "",
    custom: [],
    createdAt: "",
  };
}

export function payloadToForm(data: PayloadFormSource | null): PayloadForm {
  if (!data) return emptyForm();
  return {
    id: data.id ?? "",
    prompt: data.prompt ?? "",
    code: data.code ?? "",
    codeLanguage: data.codeLanguage ?? "",
    notes: data.notes ?? "",
    title: data.title ?? "",
    author: data.author ?? "",
    model: data.model ?? "",
    tags: (data.tags ?? []).join(", "),
    custom: (data.custom ?? []).map((item) => ({ ...item })),
    createdAt: data.createdAt ?? "",
  };
}

export function formToSubmission(form: PayloadForm): PayloadSubmission {
  return {
    id: form.id || undefined,
    prompt: form.prompt,
    code: form.code,
    codeLanguage: form.codeLanguage,
    notes: form.notes,
    title: form.title,
    author: form.author,
    model: form.model,
    tags: form.tags
      .split(",")
      .map((tag) => tag.trim())
      .filter(Boolean),
    custom: form.custom.filter((item) => item.key.trim()),
    createdAt: form.createdAt || undefined,
  };
}

export function formHasContent(form: PayloadForm): boolean {
  return Boolean(
    form.prompt.trim() ||
      form.code.trim() ||
      form.notes.trim() ||
      form.title.trim() ||
      form.author.trim() ||
      form.model.trim() ||
      form.tags.trim() ||
      form.custom.some((item) => item.key.trim() || item.value.trim()),
  );
}

export function estimateSize(value: unknown): number {
  return new Blob([JSON.stringify(value)]).size;
}
