"""Build the rich inspection payload consumed by the frontend."""

from __future__ import annotations

import json
import re

from . import exiftool, formats, office, payload as payload_mod, preview, svgmeta, xmp
from .store import Session

_SKIP_GROUPS = {"System", "ExifTool", "ZIP"}
_BINARY_RE = re.compile(r"^\(Binary data")


def _image_dimension(raw: dict, suffix: str):
    for key, value in raw.items():
        name = key.rsplit(":", 1)[-1]
        if name in {suffix, f"Exif{suffix}"} and "Thumbnail" not in key:
            return value
    return None


def _group_rank(group: str) -> int:
    if group == "File":
        return 0
    if group == "Custom":
        return 5
    if group == "EXIF":
        return 10
    if group == "IPTC":
        return 20
    if group == "XMP-dc":
        return 30
    if group.startswith("XMP-"):
        return 31
    if group == "XMP":
        return 32
    if group == "PDF":
        return 50
    if group == "PNG":
        return 51
    if group == "GIF":
        return 52
    if group == "RIFF":
        return 53
    if group == "QuickTime":
        return 54
    if group == "Photoshop":
        return 55
    if group == "ICC_Profile":
        return 90
    if group == "Composite":
        return 91
    return 70


def _tag_kind(value) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, list):
        return "list"
    return "string"


def _group_tags(raw: dict, fmt: formats.FormatInfo) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for key, value in raw.items():
        if ":" not in key:
            continue
        group, name = key.split(":", 1)
        if group in _SKIP_GROUPS:
            continue
        if group == "XML" and name.startswith("MetaForge"):
            continue
        binary = isinstance(value, str) and bool(_BINARY_RE.match(value))
        editable = formats.is_editable(key, fmt, binary)
        if binary:
            reason = "Binary value"
        elif group in formats.READ_ONLY_GROUPS:
            reason = "Read-only group"
        elif fmt.tag_engine == "office":
            reason = "Edit via document properties"
        elif not fmt.tag_write:
            reason = "This format is read-only"
        else:
            reason = "Not writable"
        groups.setdefault(group, []).append(
            {
                "tag": key,
                "name": name,
                "value": value,
                "kind": _tag_kind(value),
                "editable": editable,
                "readOnlyReason": None if editable else reason,
                "binary": binary,
            }
        )
    result = [
        {"name": group, "tags": tags}
        for group, tags in sorted(
            groups.items(), key=lambda item: (_group_rank(item[0]), item[0])
        )
    ]
    return result


def _read_xmp(path, fmt: formats.FormatInfo) -> dict:
    packet = ""
    if fmt.family == "svg":
        packet = svgmeta.read_svg_xmp(path)
    elif fmt.xmp_read:
        packet = exiftool.read_xmp_packet(path).decode("utf-8", "replace").rstrip("\x00")
    present = bool(packet.strip())
    valid, error, position = xmp.validate(packet) if present else (True, None, None)
    return {
        "supported": fmt.xmp_read,
        "writable": fmt.xmp_write,
        "note": fmt.xmp_note,
        "present": present,
        "packet": packet,
        "size": len(packet.encode("utf-8")),
        "valid": valid,
        "error": error,
        "errorPosition": position,
        "namespaces": xmp.namespaces(packet) if present else [],
    }


def inspect_session(session: Session) -> dict:
    path = session.current_path
    raw = exiftool.read_json(path)
    fmt = formats.detect(path, raw, session.name)

    office_info = None
    if fmt.office_props:
        props = office.read_props(path, fmt.family)
        office_info = {
            "core": props["core"],
            "app": props["app"],
            "custom": props["custom"],
            "editableCore": sorted(
                office.OOXML_EDITABLE_KEYS
                if fmt.family == "ooxml"
                else office.ODF_EDITABLE_KEYS
            ),
        }

    groups = _group_tags(raw, fmt)
    if office_info and office_info["custom"]:
        groups.insert(
            1 if groups and groups[0]["name"] == "File" else 0,
            {
                "name": "Custom",
                "tags": [
                    {
                        "tag": f"Custom:{name}",
                        "name": name,
                        "value": value,
                        "kind": "string",
                        "editable": False,
                        "readOnlyReason": "Edit via document properties",
                        "binary": False,
                    }
                    for name, value in sorted(office_info["custom"].items())
                ],
            },
        )

    xmp_info = _read_xmp(path, fmt)

    if fmt.payload_storage == "xmp":
        payload_data = xmp.extract_payload(xmp_info["packet"])
        storage = "xmp"
    elif fmt.payload_storage in ("ooxml", "odf"):
        payload_data = office.get_payload(path, fmt.family)
        storage = fmt.payload_storage
    else:
        payload_data = None
        storage = "none"
    payload_size = (
        len(json.dumps(payload_data, ensure_ascii=False).encode("utf-8"))
        if payload_data
        else 0
    )
    payload_info = {
        "present": payload_data is not None,
        "data": payload_data,
        "fingerprint": payload_mod.fingerprint(payload_data),
        "size": payload_size,
        "storage": storage,
    }

    preview_text = preview.extract_text(path, fmt) if fmt.preview == "text" else ""
    pages = preview.pdf_page_count(path) if fmt.family == "pdf" else None
    dimensions = None
    if fmt.family == "image":
        width = _image_dimension(raw, "ImageWidth")
        height = _image_dimension(raw, "ImageHeight")
        if width is None or height is None:
            size = str(raw.get("Composite:ImageSize") or "").split()
            if len(size) == 2:
                width, height = size
        try:
            dimensions = {"width": int(width), "height": int(height)}
        except (TypeError, ValueError):
            dimensions = None

    return {
        "file": {
            "id": session.id,
            "name": session.name,
            "size": session.current_size,
            "mime": session.mime,
            "fileType": session.file_type,
            "ext": session.ext,
            "family": fmt.family,
            "label": fmt.label,
            "createdAt": session.created_at,
            "sha256": session.current_sha256,
            "originalSize": session.versions[0]["size"] if session.versions else session.current_size,
            "dimensions": dimensions,
            "pageCount": pages,
        },
        "capabilities": {
            "xmp": {"read": fmt.xmp_read, "write": fmt.xmp_write, "note": fmt.xmp_note},
            "tags": {"write": fmt.tag_write, "engine": fmt.tag_engine},
            "officeProps": fmt.office_props,
            "payload": {"storage": fmt.payload_storage},
            "preview": fmt.preview,
        },
        "metadata": {
            "groups": groups,
            "tagCount": sum(len(group["tags"]) for group in groups),
            "editableCount": sum(
                1 for group in groups for tag in group["tags"] if tag["editable"]
            ),
        },
        "xmp": xmp_info,
        "payload": payload_info,
        "office": office_info,
        "preview": {
            "kind": fmt.preview,
            "text": preview_text,
            "url": f"/api/files/{session.id}/preview"
            if fmt.preview in ("image", "pdf")
            else None,
        },
        "versions": session.versions,
    }
