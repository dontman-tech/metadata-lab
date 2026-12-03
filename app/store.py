"""Temporary, versioned file sessions stored on disk."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile

from . import exiftool, formats, remote
from .config import DATA_DIR, MAX_UPLOAD_BYTES, SESSION_TTL_HOURS

logger = logging.getLogger(__name__)

_ID_RE = re.compile(r"^[a-f0-9]{12}$")
_EXT_RE = re.compile(r"^\.[a-z0-9]{1,10}$")


class StoreError(RuntimeError):
    pass


class NotFoundError(StoreError):
    pass


class TooLargeError(StoreError):
    pass


class UnsupportedError(StoreError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _hash_file(path: Path) -> tuple[int, str]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def _summary_from_meta(data: dict) -> dict:
    return {
        "id": data["id"],
        "name": data.get("name", "upload"),
        "size": data.get("current", {}).get("size", 0),
        "mime": data.get("mime", "application/octet-stream"),
        "fileType": data.get("fileType", "File"),
        "family": data.get("family", "other"),
        "label": data.get("label", "File"),
        "createdAt": data.get("createdAt", _now()),
        "versions": len(data.get("versions", [])),
    }


def _restore_remote_session(session_id: str) -> None:
    if not remote.enabled():
        return
    prefix = remote.session_prefix(session_id)
    session_dir = DATA_DIR / session_id
    root = session_dir.resolve()
    for pathname in remote.list_pathnames(prefix):
        relative = pathname[len(prefix) :]
        if not relative or relative.endswith("/"):
            continue
        target = (session_dir / relative).resolve()
        if not target.is_relative_to(root):
            logger.warning("Skipping unsafe remote pathname %s", pathname)
            continue
        remote.download(pathname, target)


def sanitize_name(name: str) -> str:
    name = Path(name or "upload").name
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    name = name.replace("/", "_").replace("\\", "_")
    if not name or name in (".", ".."):
        name = "upload"
    if name.startswith("-"):
        name = "_" + name
    return name[:180]


def _safe_ext(ext: str, fallback_name: str) -> str:
    ext = (ext or "").lower()
    if not ext.startswith("."):
        ext = "." + ext
    ext = re.sub(r"[^a-z0-9.]", "", ext)
    if _EXT_RE.fullmatch(ext):
        return ext
    fallback = Path(fallback_name).suffix.lower()
    if _EXT_RE.fullmatch(fallback):
        return fallback
    return ".bin"


@dataclass
class Session:
    id: str
    dir: Path
    name: str
    ext: str
    mime: str
    file_type: str
    family: str
    label: str
    created_at: str
    versions: list[dict]
    current_size: int
    current_sha256: str
    revision: int = 0
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    @property
    def current_path(self) -> Path:
        return self.dir / f"current{self.ext}"

    def version_path(self, number: int) -> Path:
        return self.dir / "versions" / f"{number:04d}{self.ext}"

    def summary(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "size": self.current_size,
            "mime": self.mime,
            "fileType": self.file_type,
            "family": self.family,
            "label": self.label,
            "createdAt": self.created_at,
            "versions": len(self.versions),
        }

    def _meta_payload(self) -> bytes:
        data = {
            "id": self.id,
            "name": self.name,
            "ext": self.ext,
            "mime": self.mime,
            "fileType": self.file_type,
            "family": self.family,
            "label": self.label,
            "createdAt": self.created_at,
            "revision": self.revision,
            "versions": self.versions,
            "current": {"size": self.current_size, "sha256": self.current_sha256},
        }
        return json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")

    def save_meta(self, sync_remote: bool = True) -> None:
        payload = self._meta_payload()
        tmp = self.dir / "meta.json.tmp"
        tmp.write_bytes(payload)
        os.replace(tmp, self.dir / "meta.json")
        if sync_remote:
            self.sync_meta()

    def sync_meta(self) -> bool:
        return remote.upload_bytes(
            remote.session_prefix(self.id) + "meta.json",
            self._meta_payload(),
            "application/json",
        )

    def add_version(self, label: str) -> dict:
        number = len(self.versions)
        destination = self.version_path(number)
        shutil.copy2(self.current_path, destination)
        size, digest = _hash_file(destination)
        entry = {
            "n": number,
            "label": label,
            "ts": _now(),
            "size": size,
            "sha256": digest,
        }
        self.versions.append(entry)
        self.current_size = size
        self.current_sha256 = digest
        self.revision += 1
        self.save_meta(sync_remote=False)
        prefix = remote.session_prefix(self.id)
        files_ok = remote.upload_file(
            prefix + f"versions/{number:04d}{self.ext}", destination, self.mime
        )
        files_ok = (
            remote.upload_file(
                prefix + f"current{self.ext}", self.current_path, self.mime
            )
            and files_ok
        )
        # Meta is written last so another instance never restores a revision
        # whose file bytes have not reached Blob yet.
        if files_ok:
            self.sync_meta()
        return entry

    def restore(self, number: int) -> None:
        if number < 0 or number >= len(self.versions):
            raise NotFoundError("That version does not exist.")
        shutil.copy2(self.version_path(number), self.current_path)
        self.add_version(f"Restored version {number}")


def _ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "incoming").mkdir(exist_ok=True)


def create_session(upload: UploadFile, filename: str) -> Session:
    _ensure_dirs()
    display_name = sanitize_name(filename or upload.filename or "upload")
    temp = DATA_DIR / "incoming" / f"{uuid.uuid4().hex}.upload"
    size = 0
    try:
        with temp.open("wb") as handle:
            while True:
                chunk = upload.file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise TooLargeError(
                        f"File is larger than the {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit."
                    )
                handle.write(chunk)
        if size == 0:
            raise UnsupportedError("The uploaded file is empty.")

        try:
            meta = exiftool.read_json(temp)
        except exiftool.ExifToolError as exc:
            raise UnsupportedError(f"ExifTool could not read this file: {exc}") from exc

        file_type = str(meta.get("File:FileType") or "").strip()
        if not file_type:
            raise UnsupportedError("The file type could not be identified.")

        fmt = formats.detect(temp, meta, display_name)
        if fmt.family == "other":
            raise UnsupportedError(
                "Unsupported format. MetaForge handles images, PDF, SVG, "
                "Office (DOCX/XLSX/PPTX) and OpenDocument (ODT/ODS/ODP) files."
            )
        ext = _safe_ext(str(meta.get("File:FileTypeExtension") or ""), display_name)
        mime = str(meta.get("File:MIMEType") or fmt.mime or "application/octet-stream")

        session_id = uuid.uuid4().hex[:12]
        session_dir = DATA_DIR / session_id
        (session_dir / "versions").mkdir(parents=True)
        current = session_dir / f"current{ext}"
        os.replace(temp, current)

        digest = hashlib.sha256()
        with current.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        sha256 = digest.hexdigest()

        version_dir = session_dir / "versions"
        shutil.copy2(current, version_dir / f"0000{ext}")

        session = Session(
            id=session_id,
            dir=session_dir,
            name=display_name,
            ext=ext,
            mime=mime,
            file_type=file_type,
            family=fmt.family,
            label=fmt.label,
            created_at=_now(),
            versions=[
                {
                    "n": 0,
                    "label": "Original",
                    "ts": _now(),
                    "size": size,
                    "sha256": sha256,
                }
            ],
            current_size=size,
            current_sha256=sha256,
            revision=1,
        )
        session.save_meta(sync_remote=False)
        prefix = remote.session_prefix(session.id)
        files_ok = remote.upload_file(prefix + f"current{ext}", current, mime)
        files_ok = (
            remote.upload_file(
                prefix + f"versions/0000{ext}", version_dir / f"0000{ext}", mime
            )
            and files_ok
        )
        if files_ok:
            session.sync_meta()
        return session
    finally:
        if temp.exists():
            temp.unlink(missing_ok=True)


def _remote_meta_revision(session_id: str) -> int | None:
    if not remote.enabled():
        return None
    incoming = DATA_DIR / "incoming"
    incoming.mkdir(parents=True, exist_ok=True)
    tmp = incoming / f"meta-{uuid.uuid4().hex}.json"
    try:
        if not remote.download(remote.session_prefix(session_id) + "meta.json", tmp):
            return None
        data = json.loads(tmp.read_text(encoding="utf-8"))
        return int(data.get("revision", -1))
    except (OSError, ValueError, TypeError):
        return None
    finally:
        tmp.unlink(missing_ok=True)


def load_session(session_id: str, sync_remote: bool = True) -> Session:
    if not _ID_RE.fullmatch(session_id or ""):
        raise NotFoundError("File not found.")
    session_dir = DATA_DIR / session_id
    meta_path = session_dir / "meta.json"
    data = None
    if meta_path.exists():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = None
    local_revision = int(data.get("revision", -1)) if data else None
    remote_revision = _remote_meta_revision(session_id) if sync_remote else None
    if remote_revision is not None and (
        local_revision is None or remote_revision > local_revision
    ):
        _restore_remote_session(session_id)
        data = None
        if meta_path.exists():
            try:
                data = json.loads(meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                data = None
    if data is None:
        raise NotFoundError("File not found or the session expired.")
    session = Session(
        id=data["id"],
        dir=session_dir,
        name=data["name"],
        ext=data["ext"],
        mime=data.get("mime", "application/octet-stream"),
        file_type=data.get("fileType", "File"),
        family=data.get("family", "other"),
        label=data.get("label", "File"),
        created_at=data.get("createdAt", _now()),
        versions=data.get("versions", []),
        current_size=data.get("current", {}).get("size", 0),
        current_sha256=data.get("current", {}).get("sha256", ""),
        revision=data.get("revision", 0),
    )
    if not session.current_path.exists():
        _restore_remote_session(session_id)
    if not session.current_path.exists():
        raise NotFoundError("The current file is missing.")
    return session


def list_sessions() -> list[dict]:
    _ensure_dirs()
    cleanup_expired()
    sessions: list[dict] = []
    for entry in DATA_DIR.iterdir():
        if not entry.is_dir() or not _ID_RE.fullmatch(entry.name):
            continue
        try:
            sessions.append(load_session(entry.name, sync_remote=False).summary())
        except (NotFoundError, OSError, json.JSONDecodeError):
            continue

    local_ids = {item["id"] for item in sessions}
    for pathname in remote.list_pathnames(remote.PREFIX):
        relative = pathname[len(remote.PREFIX) :]
        session_id = relative.split("/", 1)[0]
        if session_id in local_ids or not _ID_RE.fullmatch(session_id):
            continue
        meta_path = DATA_DIR / session_id / "meta.json"
        if not meta_path.exists():
            remote.download(remote.session_prefix(session_id) + "meta.json", meta_path)
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            sessions.append(_summary_from_meta(data))
            local_ids.add(session_id)
        except (OSError, KeyError, json.JSONDecodeError):
            continue

    sessions.sort(key=lambda item: item["createdAt"], reverse=True)
    return sessions


def delete_session(session_id: str) -> None:
    session = load_session(session_id)
    remote.delete_prefix(remote.session_prefix(session_id))
    shutil.rmtree(session.dir, ignore_errors=True)


def temp_copy(session: Session) -> Path:
    target = session.dir / f"work-{uuid.uuid4().hex}{session.ext}"
    shutil.copy2(session.current_path, target)
    return target


def commit(session: Session, work_path: Path, label: str) -> dict:
    os.replace(work_path, session.current_path)
    return session.add_version(label)


def _cleanup_remote(cutoff: float) -> None:
    if not remote.enabled():
        return
    cutoff_dt = datetime.fromtimestamp(cutoff, tz=timezone.utc)
    stale: set[str] = set()
    for pathname, uploaded_at in remote.list_entries(remote.PREFIX):
        if not pathname.endswith("/meta.json"):
            continue
        if uploaded_at.tzinfo is None:
            uploaded_at = uploaded_at.replace(tzinfo=timezone.utc)
        if uploaded_at >= cutoff_dt:
            continue
        relative = pathname[len(remote.PREFIX) :]
        session_id = relative.split("/", 1)[0]
        if _ID_RE.fullmatch(session_id):
            stale.add(session_id)
    for session_id in stale:
        remote.delete_prefix(remote.session_prefix(session_id))


def cleanup_expired() -> None:
    cutoff = time.time() - SESSION_TTL_HOURS * 3600
    if DATA_DIR.exists():
        for entry in DATA_DIR.iterdir():
            if not entry.is_dir():
                continue
            if entry.name == "incoming":
                for stale in entry.iterdir():
                    try:
                        if stale.stat().st_mtime < cutoff:
                            stale.unlink(missing_ok=True)
                    except OSError:
                        pass
                continue
            meta = entry / "meta.json"
            try:
                if meta.exists() and meta.stat().st_mtime < cutoff:
                    shutil.rmtree(entry, ignore_errors=True)
            except OSError:
                pass
    _cleanup_remote(cutoff)
