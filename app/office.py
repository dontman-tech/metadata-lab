"""Native metadata writers for Office Open XML and OpenDocument files.

ExifTool can read these formats but cannot write them, so MetaForge updates the
property parts directly while preserving the rest of the package.
"""

from __future__ import annotations

import io
import os
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from xml.sax.saxutils import quoteattr

from . import payload as payload_mod

CP_NS = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
DC_NS = "http://purl.org/dc/elements/1.1/"
DCTERMS_NS = "http://purl.org/dc/terms/"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
CUSTOM_NS = "http://schemas.openxmlformats.org/officeDocument/2006/custom-properties"
VT_NS = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
EP_NS = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"

ODF_OFFICE_NS = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
ODF_META_NS = "urn:oasis:names:tc:opendocument:xmlns:meta:1.0"

FMTID = "{D5CDD505-2E9C-101B-9397-08002B2CF9AE}"
CORE_CT = "application/vnd.openxmlformats-officedocument.core-properties+xml"
CORE_REL = "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties"
CUSTOM_CT = "application/vnd.openxmlformats-officedocument.custom-properties+xml"
CUSTOM_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/custom-properties"
APP_CT = "application/vnd.openxmlformats-officedocument.extended-properties+xml"
APP_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties"

ET.register_namespace("cp", CP_NS)
ET.register_namespace("dc", DC_NS)
ET.register_namespace("dcterms", DCTERMS_NS)
ET.register_namespace("xsi", XSI_NS)
ET.register_namespace("vt", VT_NS)
ET.register_namespace("ep", EP_NS)
ET.register_namespace("cust", CUSTOM_NS)
ET.register_namespace("ct", CT_NS)
ET.register_namespace("rel", REL_NS)
ET.register_namespace("office", ODF_OFFICE_NS)
ET.register_namespace("meta", ODF_META_NS)

CORE_MAP = {
    "title": f"{{{DC_NS}}}title",
    "subject": f"{{{DC_NS}}}subject",
    "creator": f"{{{DC_NS}}}creator",
    "description": f"{{{DC_NS}}}description",
    "keywords": f"{{{CP_NS}}}keywords",
    "lastModifiedBy": f"{{{CP_NS}}}lastModifiedBy",
    "revision": f"{{{CP_NS}}}revision",
    "category": f"{{{CP_NS}}}category",
    "contentStatus": f"{{{CP_NS}}}contentStatus",
    "identifier": f"{{{DC_NS}}}identifier",
    "language": f"{{{DC_NS}}}language",
    "created": f"{{{DCTERMS_NS}}}created",
    "modified": f"{{{DCTERMS_NS}}}modified",
}
APP_MAP = {
    "application": f"{{{EP_NS}}}Application",
    "company": f"{{{EP_NS}}}Company",
    "manager": f"{{{EP_NS}}}Manager",
    "appVersion": f"{{{EP_NS}}}AppVersion",
}
ODF_CORE_MAP = {
    "title": f"{{{DC_NS}}}title",
    "subject": f"{{{DC_NS}}}subject",
    "description": f"{{{DC_NS}}}description",
    "creator": f"{{{DC_NS}}}creator",
    "initialCreator": f"{{{ODF_META_NS}}}initial-creator",
    "generator": f"{{{ODF_META_NS}}}generator",
    "creationDate": f"{{{ODF_META_NS}}}creation-date",
    "date": f"{{{DC_NS}}}date",
    "language": f"{{{DC_NS}}}language",
    "editingCycles": f"{{{ODF_META_NS}}}editing-cycles",
    "editingDuration": f"{{{ODF_META_NS}}}editing-duration",
}

OOXML_EDITABLE_KEYS = set(CORE_MAP) | set(APP_MAP) | {"keywords"}
ODF_EDITABLE_KEYS = set(ODF_CORE_MAP) | {"keywords"}
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _safe(value: str) -> str:
    return _CONTROL.sub("", value or "")


def _xml_bytes(root: ET.Element, standalone: bool = True) -> bytes:
    declaration = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        if standalone
        else '<?xml version="1.0" encoding="UTF-8"?>\n'
    )
    return (declaration + ET.tostring(root, encoding="unicode")).encode("utf-8")


def _custom_bytes(root: ET.Element) -> bytes:
    """Serialise custom.xml with the default namespace ExifTool expects."""
    chunks = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n',
        f'<Properties xmlns="{CUSTOM_NS}" xmlns:vt="{VT_NS}">',
    ]
    for prop in root.findall(f"{{{CUSTOM_NS}}}property"):
        fmtid = quoteattr(prop.get("fmtid", FMTID))
        pid = quoteattr(prop.get("pid", "1"))
        name = quoteattr(prop.get("name", ""))
        inner = "".join(ET.tostring(child, encoding="unicode") for child in prop)
        chunks.append(
            f"<property fmtid={fmtid} pid={pid} name={name}>{inner}</property>"
        )
    chunks.append("</Properties>")
    return "".join(chunks).encode("utf-8")


def _read_entries(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def _rewrite_zip(path: Path, updates: dict[str, bytes]) -> None:
    tmp = path.with_name(path.name + ".mf-tmp")
    try:
        with zipfile.ZipFile(path) as source, zipfile.ZipFile(tmp, "w") as target:
            seen: set[str] = set()
            for info in source.infolist():
                data = updates.get(info.filename)
                if data is None:
                    data = source.read(info.filename)
                target.writestr(info, data)
                seen.add(info.filename)
            for name, data in updates.items():
                if name not in seen:
                    target.writestr(name, data)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink(missing_ok=True)


def _ensure_ooxml_part(
    entries: dict[str, bytes], part: str, content_type: str, rel_type: str
) -> None:
    part_name = "/" + part
    content_types = entries.get("[Content_Types].xml")
    if content_types:
        try:
            root = ET.fromstring(content_types)
        except ET.ParseError:
            root = None
        if root is not None:
            overrides = root.findall(f"{{{CT_NS}}}Override")
            if not any(item.get("PartName") == part_name for item in overrides):
                ET.SubElement(
                    root,
                    f"{{{CT_NS}}}Override",
                    {"PartName": part_name, "ContentType": content_type},
                )
                entries["[Content_Types].xml"] = _xml_bytes(root)

    rels = entries.get("_rels/.rels")
    if rels:
        try:
            root = ET.fromstring(rels)
        except ET.ParseError:
            root = None
        if root is not None:
            relationships = root.findall(f"{{{REL_NS}}}Relationship")
            if not any(item.get("Target") == part for item in relationships):
                used = {item.get("Id") for item in relationships}
                index = len(relationships) + 1
                while f"rIdMetaForge{index}" in used:
                    index += 1
                ET.SubElement(
                    root,
                    f"{{{REL_NS}}}Relationship",
                    {
                        "Id": f"rIdMetaForge{index}",
                        "Type": rel_type,
                        "Target": part,
                    },
                )
                entries["_rels/.rels"] = _xml_bytes(root)


def _read_core(entries: dict[str, bytes]) -> dict:
    data = entries.get("docProps/core.xml")
    if not data:
        return {}
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return {}
    result: dict = {}
    for key, qname in CORE_MAP.items():
        element = root.find(qname)
        if element is not None:
            result[key] = (element.text or "").strip()
    return result


def _read_app(entries: dict[str, bytes]) -> dict:
    data = entries.get("docProps/app.xml")
    if not data:
        return {}
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return {}
    result: dict = {}
    for key, qname in APP_MAP.items():
        element = root.find(qname)
        if element is not None:
            result[key] = (element.text or "").strip()
    return result


def _vt_value(element: ET.Element) -> str:
    children = list(element)
    if not children:
        return (element.text or "").strip()
    if len(children) == 1:
        return _vt_value(children[0])
    return ", ".join(_vt_value(child) for child in children)


def _read_custom(entries: dict[str, bytes]) -> dict[str, str]:
    data = entries.get("docProps/custom.xml")
    if not data:
        return {}
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return {}
    result: dict[str, str] = {}
    for prop in root.findall(f"{{{CUSTOM_NS}}}property"):
        name = prop.get("name") or ""
        if not name:
            continue
        result[name] = _vt_value(prop)
    return result


def read_ooxml_props(path: Path) -> dict:
    entries = _read_entries(path)
    return {
        "core": _read_core(entries),
        "app": _read_app(entries),
        "custom": _read_custom(entries),
    }


def _update_core(entries: dict[str, bytes], updates: dict) -> None:
    data = entries.get("docProps/core.xml")
    if data:
        try:
            root = ET.fromstring(data)
        except ET.ParseError:
            root = ET.Element(f"{{{CP_NS}}}coreProperties")
    else:
        root = ET.Element(f"{{{CP_NS}}}coreProperties")

    for key, value in updates.items():
        qname = CORE_MAP.get(key)
        if qname is None:
            continue
        element = root.find(qname)
        if value is None:
            if element is not None:
                root.remove(element)
            continue
        if element is None:
            element = ET.SubElement(root, qname)
        if isinstance(value, list):
            value = ", ".join(str(item) for item in value)
        element.text = _safe(str(value))
        if key in ("created", "modified"):
            element.set(f"{{{XSI_NS}}}type", "dcterms:W3CDTF")
    entries["docProps/core.xml"] = _xml_bytes(root)
    _ensure_ooxml_part(entries, "docProps/core.xml", CORE_CT, CORE_REL)


def _update_app(entries: dict[str, bytes], updates: dict) -> None:
    data = entries.get("docProps/app.xml")
    if data:
        try:
            root = ET.fromstring(data)
        except ET.ParseError:
            root = ET.Element(f"{{{EP_NS}}}Properties")
    else:
        root = ET.Element(f"{{{EP_NS}}}Properties")
    for key, value in updates.items():
        qname = APP_MAP.get(key)
        if qname is None:
            continue
        element = root.find(qname)
        if value is None:
            if element is not None:
                root.remove(element)
            continue
        if element is None:
            element = ET.SubElement(root, qname)
        element.text = _safe(str(value))
    entries["docProps/app.xml"] = _xml_bytes(root)
    _ensure_ooxml_part(entries, "docProps/app.xml", APP_CT, APP_REL)


def _update_custom(
    entries: dict[str, bytes], updates: dict[str, str | None], removes: list[str]
) -> None:
    data = entries.get("docProps/custom.xml")
    if data:
        try:
            root = ET.fromstring(data)
        except ET.ParseError:
            root = ET.Element(f"{{{CUSTOM_NS}}}Properties")
    else:
        root = ET.Element(f"{{{CUSTOM_NS}}}Properties")

    properties = {
        prop.get("name"): prop
        for prop in root.findall(f"{{{CUSTOM_NS}}}property")
        if prop.get("name")
    }
    pids = []
    for prop in properties.values():
        try:
            pids.append(int(prop.get("pid", "0")))
        except ValueError:
            pass
    next_pid = (max(pids) if pids else 1) + 1

    for name in removes:
        prop = properties.pop(name, None)
        if prop is not None:
            root.remove(prop)

    for name, value in updates.items():
        prop = properties.get(name)
        if value is None:
            if prop is not None:
                root.remove(prop)
                properties.pop(name, None)
            continue
        if prop is None:
            prop = ET.SubElement(root, f"{{{CUSTOM_NS}}}property")
            prop.set("fmtid", FMTID)
            prop.set("pid", str(next_pid))
            next_pid += 1
            prop.set("name", name)
            properties[name] = prop
        for child in list(prop):
            prop.remove(child)
        vt = ET.SubElement(prop, f"{{{VT_NS}}}lpwstr")
        vt.text = _safe(str(value))

    entries["docProps/custom.xml"] = _custom_bytes(root)
    _ensure_ooxml_part(entries, "docProps/custom.xml", CUSTOM_CT, CUSTOM_REL)


def write_ooxml_props(
    path: Path,
    core_updates: dict | None = None,
    app_updates: dict | None = None,
    custom_updates: dict[str, str | None] | None = None,
    custom_remove: list[str] | None = None,
) -> None:
    entries = _read_entries(path)
    if core_updates:
        _update_core(entries, core_updates)
    if app_updates:
        _update_app(entries, app_updates)
    if custom_updates or custom_remove:
        _update_custom(entries, custom_updates or {}, custom_remove or [])
    _rewrite_zip(path, entries)


def _register_odf_namespaces(data: bytes) -> None:
    try:
        for _event, (prefix, uri) in ET.iterparse(
            io.BytesIO(data), events=("start-ns",)
        ):
            if prefix and re.fullmatch(r"[A-Za-z_][\w.-]*", prefix):
                try:
                    ET.register_namespace(prefix, uri)
                except ValueError:
                    pass
    except ET.ParseError:
        pass


def read_odf_props(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        data = archive.read("meta.xml")
    _register_odf_namespaces(data)
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return {"core": {}, "app": {}, "custom": {}}
    meta = root.find(f"{{{ODF_OFFICE_NS}}}meta")
    core: dict = {}
    custom: dict[str, str] = {}
    if meta is not None:
        for key, qname in ODF_CORE_MAP.items():
            element = meta.find(qname)
            if element is not None:
                core[key] = (element.text or "").strip()
        core["keywords"] = [
            (element.text or "").strip()
            for element in meta.findall(f"{{{ODF_META_NS}}}keyword")
            if (element.text or "").strip()
        ]
        for element in meta.findall(f"{{{ODF_META_NS}}}user-defined"):
            name = element.get(f"{{{ODF_META_NS}}}name")
            if name:
                custom[name] = (element.text or "").strip()
    return {"core": core, "app": {}, "custom": custom}


def write_odf_props(
    path: Path,
    core_updates: dict | None = None,
    custom_updates: dict[str, str | None] | None = None,
    custom_remove: list[str] | None = None,
) -> None:
    with zipfile.ZipFile(path) as archive:
        data = archive.read("meta.xml")
    _register_odf_namespaces(data)
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError(f"meta.xml is not valid XML: {exc}") from exc
    meta = root.find(f"{{{ODF_OFFICE_NS}}}meta")
    if meta is None:
        meta = ET.SubElement(root, f"{{{ODF_OFFICE_NS}}}meta")

    for key, value in (core_updates or {}).items():
        if key == "keywords":
            for element in meta.findall(f"{{{ODF_META_NS}}}keyword"):
                meta.remove(element)
            values = value if isinstance(value, list) else str(value).split(",")
            for item in values:
                item = _safe(str(item)).strip()
                if item:
                    element = ET.SubElement(meta, f"{{{ODF_META_NS}}}keyword")
                    element.text = item
            continue
        qname = ODF_CORE_MAP.get(key)
        if qname is None:
            continue
        element = meta.find(qname)
        if value is None:
            if element is not None:
                meta.remove(element)
            continue
        if element is None:
            element = ET.SubElement(meta, qname)
        element.text = _safe(str(value))

    for name in custom_remove or []:
        for element in meta.findall(f"{{{ODF_META_NS}}}user-defined"):
            if element.get(f"{{{ODF_META_NS}}}name") == name:
                meta.remove(element)

    for name, value in (custom_updates or {}).items():
        existing = None
        for element in meta.findall(f"{{{ODF_META_NS}}}user-defined"):
            if element.get(f"{{{ODF_META_NS}}}name") == name:
                existing = element
                break
        if value is None:
            if existing is not None:
                meta.remove(existing)
            continue
        if existing is None:
            existing = ET.SubElement(meta, f"{{{ODF_META_NS}}}user-defined")
            existing.set(f"{{{ODF_META_NS}}}name", name)
        existing.text = _safe(str(value))

    _rewrite_zip(path, {"meta.xml": _xml_bytes(root, standalone=False)})


def read_props(path: Path, family: str) -> dict:
    if family == "ooxml":
        return read_ooxml_props(path)
    if family == "odf":
        return read_odf_props(path)
    return {"core": {}, "app": {}, "custom": {}}


def _merge_keywords(existing, tags: list[str]) -> list[str]:
    if isinstance(existing, list):
        current = [str(item).strip() for item in existing if str(item).strip()]
    else:
        current = [item.strip() for item in str(existing or "").split(",") if item.strip()]
    return list(dict.fromkeys([*current, *[tag for tag in tags if tag]]))


def mirror_updates(existing: dict, data: dict) -> dict:
    updates: dict = {}
    summary = payload_mod.summary(data)
    if summary and not existing.get("description"):
        updates["description"] = summary
    if data.get("title") and not existing.get("title"):
        updates["title"] = data["title"]
    if data.get("author") and not existing.get("creator"):
        updates["creator"] = data["author"]
    tags = [tag for tag in data.get("tags") or [] if tag]
    if tags:
        updates["keywords"] = _merge_keywords(existing.get("keywords"), tags)
    return updates


def write_payload(path: Path, family: str, data: dict, mirror: bool) -> None:
    props = payload_mod.custom_properties(data)
    existing = read_props(path, family)
    removes = [
        name
        for name in existing["custom"]
        if name.startswith("MetaForge.") and name not in props
    ]
    core_updates = mirror_updates(existing["core"], data) if mirror else {}
    if family == "ooxml":
        write_ooxml_props(path, core_updates=core_updates, custom_updates=props, custom_remove=removes)
    else:
        write_odf_props(path, core_updates=core_updates, custom_updates=props, custom_remove=removes)


def remove_payload(path: Path, family: str) -> None:
    existing = read_props(path, family)
    removes = [name for name in existing["custom"] if name.startswith("MetaForge.")]
    if not removes:
        return
    if family == "ooxml":
        write_ooxml_props(path, custom_remove=removes)
    else:
        write_odf_props(path, custom_remove=removes)


def get_payload(path: Path, family: str) -> dict | None:
    return payload_mod.from_custom_properties(read_props(path, family)["custom"])
