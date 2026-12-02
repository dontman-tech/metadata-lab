export type TagValue = string | number | boolean | string[] | null;

export interface Tag {
  tag: string;
  name: string;
  value: TagValue;
  kind: string;
  editable: boolean;
  readOnlyReason: string | null;
  binary: boolean;
}

export interface TagGroup {
  name: string;
  tags: Tag[];
}

export interface FileInfo {
  id: string;
  name: string;
  size: number;
  mime: string;
  fileType: string;
  ext: string;
  family: string;
  label: string;
  createdAt: string;
  sha256: string;
  originalSize: number;
  dimensions: { width: number; height: number } | null;
  pageCount: number | null;
}

export interface Capabilities {
  xmp: { read: boolean; write: boolean; note: string | null };
  tags: { write: boolean; engine: string };
  officeProps: boolean;
  payload: { storage: string };
  preview: string;
}

export interface XmpInfo {
  supported: boolean;
  writable: boolean;
  note: string | null;
  present: boolean;
  packet: string;
  size: number;
  valid: boolean;
  error: string | null;
  errorPosition: { line: number; column: number } | null;
  namespaces: { prefix: string; uri: string }[];
}

export interface PayloadData {
  id: string;
  prompt: string;
  code: string;
  codeLanguage: string;
  notes: string;
  title: string;
  author: string;
  model: string;
  tags: string[];
  custom: { key: string; value: string }[];
  createdAt: string;
  app: string;
}

export interface PayloadInfo {
  present: boolean;
  data: PayloadData | null;
  fingerprint: string;
  size: number;
  storage: string;
}

export interface OfficeInfo {
  core: Record<string, string | string[]>;
  app: Record<string, string>;
  custom: Record<string, string>;
  editableCore: string[];
}

export interface Version {
  n: number;
  label: string;
  ts: string;
  size: number;
  sha256: string;
}

export interface Inspect {
  file: FileInfo;
  capabilities: Capabilities;
  metadata: {
    groups: TagGroup[];
    tagCount: number;
    editableCount: number;
  };
  xmp: XmpInfo;
  payload: PayloadInfo;
  office: OfficeInfo | null;
  preview: { kind: string; text: string; url: string | null };
  versions: Version[];
}

export interface FileSummary {
  id: string;
  name: string;
  size: number;
  mime: string;
  fileType: string;
  family: string;
  label: string;
  createdAt: string;
  versions: number;
}

export interface FormatCapability {
  key: string;
  label: string;
  family: string;
  mime: string;
  xmp_read: boolean;
  xmp_write: boolean;
  xmp_note: string | null;
  tag_engine: string;
  tag_write: boolean;
  office_props: boolean;
  payload_storage: string;
  preview: string;
}

export interface AppMeta {
  app: { name: string; version: string };
  exiftool: string;
  limits: {
    uploadBytes: number;
    xmpBytes: number;
    payloadBytes: number;
    tagEdits: number;
  };
  formats: FormatCapability[];
}

export type Tab = "overview" | "metadata" | "xmp" | "embed" | "history";

export interface PayloadForm {
  id: string;
  prompt: string;
  code: string;
  codeLanguage: string;
  notes: string;
  title: string;
  author: string;
  model: string;
  tags: string;
  custom: { key: string; value: string }[];
  createdAt: string;
}

export interface ToastMessage {
  id: number;
  kind: "success" | "error" | "info";
  title: string;
  detail?: string;
}
