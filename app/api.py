"""HTTP API for MetaForge."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from . import (
    exiftool,
    formats,
    office,
    payload as payload_mod,
    remote,
    service,
    store,
    svgmeta,
    xmp,
)
from .config import (
    APP_NAME,
    APP_VERSION,
    MAX_PAYLOAD_BYTES,
    MAX_TAG_EDITS,
    MAX_UPLOAD_BYTES,
    MAX_XMP_BYTES,
)
from .payload import Payload

router = APIRouter(prefix="/api")

TAG_VALUE_LIMIT = 100_000
PROPERTY_VALUE_LIMIT = 40_000
CUSTOM_KEY_RE = re.compile(r"^[A-Za-z0-9_. -]{1,64}$")


class TagEdit(BaseModel):
    tag: str
    value: str | list[str]


class TagsRequest(BaseModel):
    sets: list[TagEdit] = Field(default_factory=list)
    delete: list[str] = Field(default_factory=list)


class XmpRequest(BaseModel):
    packet: str


class XmpPacketRequest(BaseModel):
    packet: str


class PayloadRequest(BaseModel):
    payload: Payload | None = None
    mirror: bool = False
    remove: bool = False


class OfficePropsRequest(BaseModel):
    core: dict[str, str | None] = Field(default_factory=dict)
    custom: dict[str, str | None] = Field(default_factory=dict)


class RevertRequest(BaseModel):
    version: int = Field(ge=0)


def _fmt(session: store.Session) -> formats.FormatInfo:
    return formats.detect(
        session.current_path, {"File:FileType": session.file_type}, session.name
    )


def _read_xmp(path: Path, fmt: formats.FormatInfo) -> str:
    if fmt.family == "svg":
        return svgmeta.read_svg_xmp(path)
    if fmt.xmp_read:
        return exiftool.read_xmp_packet(path).decode("utf-8", "replace").rstrip("\x00")
    return ""


def _write_xmp(path: Path, fmt: formats.FormatInfo, packet: str) -> None:
    if fmt.family == "svg":
        svgmeta.write_svg_xmp(path, packet)
    else:
        exiftool.write_xmp_packet(path, packet)


def _apply(session: store.Session, label: str, mutator) -> dict:
    with session.lock:
        work = store.temp_copy(session)
        try:
            mutator(work)
            meta = exiftool.read_json(work)
            fmt = formats.detect(work, meta, session.name)
            formats.validate_file(work, fmt)
            store.commit(session, work, label)
        finally:
            if work.exists():
                work.unlink(missing_ok=True)
    return service.inspect_session(session)


def _validate_tag(tag: str, fmt: formats.FormatInfo) -> None:
    if not formats.valid_tag_syntax(tag):
        raise HTTPException(400, f"Invalid tag name: {tag}")
    if not formats.is_editable(tag, fmt):
        raise HTTPException(400, f"{tag} is not writable for {fmt.label}.")


def _version_name(session: store.Session, version: int) -> str:
    path = Path(session.name)
    stem = path.stem or "file"
    suffix = path.suffix or session.ext
    if version == 0:
        return f"{stem}-original{suffix}"
    return f"{stem}-v{version}{suffix}"


@router.get("/meta")
def meta() -> dict:
    return {
        "app": {"name": APP_NAME, "version": APP_VERSION},
        "exiftool": exiftool.version(),
        "storage": remote.status(),
        "limits": {
            "uploadBytes": MAX_UPLOAD_BYTES,
            "xmpBytes": MAX_XMP_BYTES,
            "payloadBytes": MAX_PAYLOAD_BYTES,
            "tagEdits": MAX_TAG_EDITS,
        },
        "formats": formats.capability_matrix(),
    }


@router.get("/health")
def health() -> dict:
    return {"ok": True, "exiftool": exiftool.version(), "storage": remote.status()}


@router.post("/xmp/validate")
def xmp_validate(request: XmpPacketRequest) -> dict:
    valid, error, position = xmp.validate(request.packet)
    return {"valid": valid, "error": error, "position": position}


@router.post("/xmp/format")
def xmp_format(request: XmpPacketRequest) -> dict:
    valid, error, position = xmp.validate(request.packet)
    if not valid:
        raise HTTPException(
            422, detail={"message": f"Invalid XMP packet: {error}", "position": position}
        )
    return {"packet": xmp.pretty(request.packet)}


@router.post("/xmp/repair")
def xmp_repair(request: XmpPacketRequest) -> dict:
    packet, changes, error, position = xmp.repair(request.packet)
    return {
        "valid": packet is not None,
        "packet": packet,
        "changes": changes,
        "error": error,
        "position": position,
    }


@router.get("/files")
def list_files() -> dict:
    return {"files": store.list_sessions()}


@router.post("/files")
def upload(file: UploadFile = File(...)) -> dict:
    session = store.create_session(file, file.filename or "upload")
    return service.inspect_session(session)


@router.get("/files/{session_id}")
def get_file(session_id: str) -> dict:
    session = store.load_session(session_id)
    return service.inspect_session(session)


@router.delete("/files/{session_id}")
def delete_file(session_id: str) -> dict:
    store.delete_session(session_id)
    return {"ok": True}


@router.get("/files/{session_id}/download")
def download(session_id: str, version: int | None = Query(default=None, ge=0)):
    session = store.load_session(session_id)
    if version is None:
        path = session.current_path
        name = session.name
    else:
        if version >= len(session.versions):
            raise HTTPException(404, "That version does not exist.")
        path = session.version_path(version)
        name = _version_name(session, version)
    if not path.exists():
        raise HTTPException(404, "File not found.")
    return FileResponse(path, media_type=session.mime, filename=name)


@router.get("/files/{session_id}/preview")
def preview(session_id: str):
    session = store.load_session(session_id)
    fmt = _fmt(session)
    if fmt.preview not in ("image", "pdf"):
        raise HTTPException(404, "No inline preview for this format.")
    headers = {"Cache-Control": "no-store"}
    if fmt.family == "svg":
        headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        )
    return FileResponse(
        session.current_path,
        media_type=session.mime,
        content_disposition_type="inline",
        headers=headers,
    )


@router.get("/files/{session_id}/xmp-sidecar")
def xmp_sidecar(session_id: str):
    session = store.load_session(session_id)
    fmt = _fmt(session)
    packet = _read_xmp(session.current_path, fmt)

    if not packet.strip():
        payload_data = None
        core: dict = {}
        if fmt.office_props:
            props = office.read_props(session.current_path, fmt.family)
            core = props["core"]
            payload_data = payload_mod.from_custom_properties(props["custom"])
        else:
            core = {"title": Path(session.name).stem}
        packet = xmp.build_packet(payload_data, core)

    filename = f"{Path(session.name).stem or 'file'}.xmp"
    ascii_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    headers = {
        "Content-Disposition": (
            f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(filename)}'
        ),
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
    }
    return Response(packet, media_type="application/rdf+xml", headers=headers)


@router.post("/files/{session_id}/tags")
def edit_tags(session_id: str, request: TagsRequest) -> dict:
    session = store.load_session(session_id)
    fmt = _fmt(session)
    if not fmt.tag_write:
        raise HTTPException(400, f"{fmt.label} metadata is read-only in MetaForge.")

    sets: list[tuple[str, str | list[str]]] = []
    for item in request.sets:
        tag = item.tag.strip()
        _validate_tag(tag, fmt)
        if isinstance(item.value, list):
            values = [str(value) for value in item.value]
            if any(len(value) > TAG_VALUE_LIMIT for value in values):
                raise HTTPException(400, f"Value for {tag} is too long.")
            sets.append((tag, values))
        else:
            value = str(item.value)
            if len(value) > TAG_VALUE_LIMIT:
                raise HTTPException(400, f"Value for {tag} is too long.")
            sets.append((tag, value))

    deletes = [tag.strip() for tag in request.delete]
    for tag in deletes:
        _validate_tag(tag, fmt)

    if not sets and not deletes:
        raise HTTPException(400, "No metadata edits were supplied.")
    if len(sets) + len(deletes) > MAX_TAG_EDITS:
        raise HTTPException(400, f"Too many edits (limit {MAX_TAG_EDITS}).")

    count = len(sets) + len(deletes)
    label = f"Updated {count} tag{'s' if count != 1 else ''}"

    def mutate(work: Path) -> None:
        exiftool.write_tags(work, sets, deletes)

    return _apply(session, label, mutate)


@router.post("/files/{session_id}/xmp")
def edit_xmp(session_id: str, request: XmpRequest) -> dict:
    session = store.load_session(session_id)
    fmt = _fmt(session)
    if not fmt.xmp_write:
        raise HTTPException(400, f"{fmt.label} does not support writing an embedded XMP packet.")
    if len(request.packet.encode("utf-8")) > MAX_XMP_BYTES:
        raise HTTPException(413, "The XMP packet exceeds the size limit.")
    valid, error, position = xmp.validate(request.packet)
    if not valid:
        raise HTTPException(
            422, detail={"message": f"Invalid XMP packet: {error}", "position": position}
        )

    def mutate(work: Path) -> None:
        _write_xmp(work, fmt, request.packet)
        if request.packet.strip() and not _read_xmp(work, fmt).strip():
            raise ValueError("The packet could not be embedded in this file.")

    return _apply(session, "Replaced XMP packet", mutate)


@router.post("/files/{session_id}/payload")
def embed_payload(session_id: str, request: PayloadRequest) -> dict:
    session = store.load_session(session_id)
    fmt = _fmt(session)
    if fmt.payload_storage == "none":
        raise HTTPException(400, f"{fmt.label} has no supported payload storage.")
    if fmt.payload_storage == "xmp" and not fmt.xmp_write:
        raise HTTPException(400, f"{fmt.label} does not support writing XMP.")

    if request.remove:
        def remove(work: Path) -> None:
            if fmt.payload_storage == "xmp":
                packet = _read_xmp(work, fmt)
                if packet.strip():
                    _write_xmp(work, fmt, xmp.remove_payload(packet))
            else:
                office.remove_payload(work, fmt.family)

        return _apply(session, "Removed embedded payload", remove)

    if request.payload is None:
        raise HTTPException(400, "A payload is required.")
    data = payload_mod.prepare(request.payload)

    def mutate(work: Path) -> None:
        if fmt.payload_storage == "xmp":
            packet = _read_xmp(work, fmt)
            merged = xmp.merge_payload(packet, data, mirror=request.mirror)
            _write_xmp(work, fmt, merged)
        else:
            office.write_payload(work, fmt.family, data, request.mirror)

    return _apply(session, "Embedded payload", mutate)


@router.post("/files/{session_id}/office-props")
def edit_office_props(session_id: str, request: OfficePropsRequest) -> dict:
    session = store.load_session(session_id)
    fmt = _fmt(session)
    if not fmt.office_props:
        raise HTTPException(400, "This format does not use Office/ODF properties.")

    allowed = (
        office.OOXML_EDITABLE_KEYS if fmt.family == "ooxml" else office.ODF_EDITABLE_KEYS
    )
    core_updates: dict[str, str | None] = {}
    app_updates: dict[str, str | None] = {}
    for key, value in request.core.items():
        if key not in allowed:
            raise HTTPException(400, f"Unknown document property: {key}")
        if value is not None and len(str(value)) > PROPERTY_VALUE_LIMIT:
            raise HTTPException(400, f"Value for {key} is too long.")
        if key in office.APP_MAP:
            app_updates[key] = value
        else:
            core_updates[key] = value

    custom_updates: dict[str, str | None] = {}
    for key, value in request.custom.items():
        if not CUSTOM_KEY_RE.fullmatch(key):
            raise HTTPException(400, f"Invalid custom property name: {key}")
        if key.lower().startswith("metaforge."):
            raise HTTPException(400, "The MetaForge.* namespace is reserved for payloads.")
        if value is not None and len(str(value)) > PROPERTY_VALUE_LIMIT:
            raise HTTPException(400, f"Value for {key} is too long.")
        custom_updates[key] = value
    if len(custom_updates) > 64:
        raise HTTPException(400, "Too many custom properties (limit 64).")
    if not core_updates and not app_updates and not custom_updates:
        raise HTTPException(400, "No property edits were supplied.")

    removes = [key for key, value in custom_updates.items() if value is None]
    updates = {key: value for key, value in custom_updates.items() if value is not None}

    def mutate(work: Path) -> None:
        if fmt.family == "ooxml":
            office.write_ooxml_props(
                work,
                core_updates=core_updates or None,
                app_updates=app_updates or None,
                custom_updates=updates or None,
                custom_remove=removes or None,
            )
        else:
            office.write_odf_props(
                work,
                core_updates=core_updates or None,
                custom_updates=updates or None,
                custom_remove=removes or None,
            )

    return _apply(session, "Updated document properties", mutate)


@router.post("/files/{session_id}/revert")
def revert(session_id: str, request: RevertRequest) -> dict:
    session = store.load_session(session_id)
    with session.lock:
        session.restore(request.version)
    return service.inspect_session(session)
