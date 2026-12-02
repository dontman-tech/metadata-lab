"""XMP packet parsing, merging and the MetaForge payload namespace."""

from __future__ import annotations

import io
import json
import re
import threading
import xml.etree.ElementTree as ET

from .config import MAX_XMP_BYTES

MF_NS = "https://metaforge.app/ns/1.0/"
MF_PREFIX = "mf"
SCHEMA_URI = "https://metaforge.app/schema/payload/1.0"
RDF_NS = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
X_NS = "adobe:ns:meta/"
DC_NS = "http://purl.org/dc/elements/1.1/"
XMP_NS = "http://ns.adobe.com/xap/1.0/"
PDF_NS = "http://ns.adobe.com/pdf/1.3/"
PHOTOSHOP_NS = "http://ns.adobe.com/photoshop/1.0/"
IPTC_CORE_NS = "http://iptc.org/std/Iptc4xmpCore/1.0/xmlns/"
XMP_MM_NS = "http://ns.adobe.com/xap/1.0/mm/"
XML_NS = "http://www.w3.org/XML/1998/namespace"

XMPTK = "MetaForge 1.0"
_XPACKET_BEGIN = '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
_XPACKET_END = '<?xpacket end="w"?>'

_DEFAULT_PREFIXES = {
    "x": X_NS,
    "rdf": RDF_NS,
    "dc": DC_NS,
    "xmp": XMP_NS,
    "pdf": PDF_NS,
    "photoshop": PHOTOSHOP_NS,
    "iptc": IPTC_CORE_NS,
    "xmpMM": XMP_MM_NS,
    "mf": MF_NS,
    "exif": "http://ns.adobe.com/exif/1.0/",
    "tiff": "http://ns.adobe.com/tiff/1.0/",
    "aux": "http://ns.adobe.com/exif/1.0/aux/",
    "crs": "http://ns.adobe.com/camera-raw-settings/1.0/",
    "lr": "http://ns.adobe.com/lightroom/1.0/",
    "stEvt": "http://ns.adobe.com/xap/1.0/sType/ResourceEvent#",
    "stRef": "http://ns.adobe.com/xap/1.0/sType/ResourceRef#",
    "xmpDM": "http://ns.adobe.com/xmp/1.0/DynamicMedia/",
    "Iptc4xmpExt": "http://iptc.org/std/Iptc4xmpExt/2008-02-29/",
    "plus": "http://ns.useplus.org/ldf/xmp/1.0/",
    "GPano": "http://ns.google.com/photos/1.0/panorama/",
    "MicrosoftPhoto": "http://ns.microsoft.com/photo/1.2/",
    "GAudio": "http://ns.google.com/photos/1.0/audio/",
    "GDepth": "http://ns.google.com/photos/1.0/depthmap/",
    "GImage": "http://ns.google.com/photos/1.0/image/",
    "drone-dji": "http://www.dji.com/drone-dji/1.0/",
}

_NS_LOCK = threading.Lock()


def _register_namespace(prefix: str, uri: str) -> None:
    if not prefix or not uri:
        return
    if not re.fullmatch(r"[A-Za-z_][\w.-]*", prefix):
        return
    try:
        ET.register_namespace(prefix, uri)
    except ValueError:
        pass


for _prefix, _uri in _DEFAULT_PREFIXES.items():
    _register_namespace(_prefix, _uri)


def register_packet_namespaces(packet: str) -> None:
    """Preserve prefixes declared by the packet so re-serialisation stays readable."""
    try:
        with _NS_LOCK:
            for _event, (prefix, uri) in ET.iterparse(
                io.StringIO(packet), events=("start-ns",)
            ):
                _register_namespace(prefix, uri)
    except ET.ParseError:
        pass


def parse(packet: str) -> ET.Element:
    return ET.fromstring(packet)


def validate(packet: str) -> tuple[bool, str | None, dict | None]:
    if not packet or not packet.strip():
        return False, "The XMP packet is empty.", None
    if len(packet.encode("utf-8")) > MAX_XMP_BYTES:
        return False, "The XMP packet exceeds the size limit.", None
    try:
        root = ET.fromstring(packet)
    except ET.ParseError as exc:
        line, column = getattr(exc, "position", (0, 0))
        return False, str(exc), {"line": line, "column": column}
    is_xmpmeta = root.tag == f"{{{X_NS}}}xmpmeta"
    is_rdf = root.tag == f"{{{RDF_NS}}}RDF"
    has_rdf = root.find(f".//{{{RDF_NS}}}RDF") is not None
    if not (is_xmpmeta or is_rdf or has_rdf):
        return False, "Root element must be x:xmpmeta or rdf:RDF.", None
    return True, None, None


def _rdf_root(root: ET.Element, create: bool = False) -> ET.Element | None:
    if root.tag == f"{{{RDF_NS}}}RDF":
        return root
    rdf = root.find(f"{{{RDF_NS}}}RDF")
    if rdf is None and create:
        rdf = ET.SubElement(root, f"{{{RDF_NS}}}RDF")
    return rdf


def _description(rdf: ET.Element) -> ET.Element:
    descriptions = rdf.findall(f"{{{RDF_NS}}}Description")
    for desc in descriptions:
        if desc.get(f"{{{RDF_NS}}}about", "") == "":
            return desc
    if descriptions:
        return descriptions[0]
    desc = ET.SubElement(rdf, f"{{{RDF_NS}}}Description")
    desc.set(f"{{{RDF_NS}}}about", "")
    return desc


def create_root() -> ET.Element:
    root = ET.Element(f"{{{X_NS}}}xmpmeta")
    root.set(f"{{{X_NS}}}xmptk", XMPTK)
    return root


def serialize(root: ET.Element) -> str:
    xml = ET.tostring(root, encoding="unicode")
    return f"{_XPACKET_BEGIN}\n{xml}\n{_XPACKET_END}"


def pretty(packet: str) -> str:
    root = parse(packet)
    ET.indent(root, space="  ")
    return serialize(root)


_XML_DECL_RE = re.compile(r"<\?xml[^>]*\?>", re.IGNORECASE)
_XPACKET_RE = re.compile(r"<\?xpacket.*?\?>", re.DOTALL)
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_BARE_AMP_RE = re.compile(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9A-Fa-f]+;)")
_TAG_RE = re.compile(
    r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<!DOCTYPE[^>]*>|</?[^>]+>",
    re.DOTALL,
)


def _try_parse(packet: str) -> ET.Element | None:
    try:
        return ET.fromstring(packet)
    except ET.ParseError:
        return None


def _auto_close(packet: str) -> str:
    """Close unbalanced elements without touching text, comments or CDATA."""
    output: list[str] = []
    stack: list[str] = []
    cursor = 0
    for match in _TAG_RE.finditer(packet):
        output.append(packet[cursor : match.start()])
        cursor = match.end()
        token = match.group(0)
        if token.startswith(("<!--", "<![CDATA[", "<?", "<!")):
            output.append(token)
            continue
        if token.startswith("</"):
            name = token[2:-1].strip().split()[0]
            if stack and stack[-1] == name:
                stack.pop()
                output.append(token)
            elif name in stack:
                while stack and stack[-1] != name:
                    output.append(f"</{stack.pop()}>")
                if stack:
                    stack.pop()
                    output.append(token)
            continue
        name_match = re.match(r"<\s*([^\s/>]+)", token)
        if not name_match:
            output.append(token)
            continue
        output.append(token)
        if not token.rstrip().endswith("/>"):
            stack.append(name_match.group(1))
    output.append(packet[cursor:])
    while stack:
        output.append(f"</{stack.pop()}>")
    return "".join(output)


def _inject_namespaces(packet: str) -> tuple[str, bool]:
    declared = set(re.findall(r"xmlns:([A-Za-z_][\w.-]*)\s*=", packet))
    used = set(re.findall(r"</?([A-Za-z_][\w.-]*):", packet))
    used |= set(re.findall(r"\b([A-Za-z_][\w.-]*):[\w.-]+\s*=", packet))
    missing = sorted(
        prefix
        for prefix in used
        if prefix not in declared and prefix in _DEFAULT_PREFIXES
    )
    if not missing:
        return packet, False
    additions = " ".join(
        f'xmlns:{prefix}="{_DEFAULT_PREFIXES[prefix]}"' for prefix in missing
    )
    match = re.search(r"<[A-Za-z_][\w.-]*(?::[A-Za-z_][\w.-]*)?(?=[\s>])", packet)
    if not match:
        return packet, False
    return f"{packet[:match.end()]} {additions}{packet[match.end():]}", True


def _wrap_fragment(packet: str) -> str | None:
    body = packet.strip()
    if not body:
        return None
    if "<x:xmpmeta" in body:
        return body
    namespaces = " ".join(
        f'xmlns:{prefix}="{uri}"'
        for prefix, uri in _DEFAULT_PREFIXES.items()
        if prefix not in {"x", "rdf"}
    )
    if "<rdf:RDF" in body:
        return (
            f'<x:xmpmeta xmlns:x="{X_NS}" x:xmptk="{XMPTK}">'
            f"{body}</x:xmpmeta>"
        )
    if "<rdf:Description" in body or "<dc:" in body or "<mf:" in body:
        return (
            f'<x:xmpmeta xmlns:x="{X_NS}" x:xmptk="{XMPTK}">'
            f'<rdf:RDF xmlns:rdf="{RDF_NS}" {namespaces}>'
            f"{body}</rdf:RDF></x:xmpmeta>"
        )
    return None


def repair(packet: str) -> tuple[str | None, list[str], str | None, dict | None]:
    """Best-effort repair of common XMP packet defects.

    Returns the repaired packet, a list of human-readable changes, and an
    error/position pair when the input cannot be recovered.
    """
    changes: list[str] = []
    if not packet or not packet.strip():
        return None, changes, "The XMP packet is empty.", None
    if len(packet.encode("utf-8")) > MAX_XMP_BYTES:
        return None, changes, "The XMP packet exceeds the size limit.", None

    text = packet
    if "\ufeff" in text:
        text = text.replace("\ufeff", "")
        changes.append("Removed stray byte-order mark.")
    if _XML_DECL_RE.search(text):
        text = _XML_DECL_RE.sub("", text)
        changes.append("Removed an XML declaration from inside the packet.")
    if _XPACKET_RE.search(text):
        text = _XPACKET_RE.sub("", text)
        changes.append("Normalised the xpacket processing instructions.")
    text = text.strip()

    cleaned = _CONTROL_RE.sub("", text)
    if cleaned != text:
        text = cleaned
        changes.append("Removed illegal control characters.")

    escaped = _BARE_AMP_RE.sub("&amp;", text)
    if escaped != text:
        text = escaped
        changes.append("Escaped unescaped ampersands.")

    root = _try_parse(text)
    if root is None:
        text, injected = _inject_namespaces(text)
        if injected:
            changes.append("Added missing namespace declarations.")
            root = _try_parse(text)
    if root is None:
        closed = _auto_close(text)
        if closed != text:
            text = closed
            changes.append("Closed unbalanced XML tags.")
            root = _try_parse(text)
    if root is None:
        wrapped = _wrap_fragment(text)
        if wrapped and wrapped != text:
            text = wrapped
            changes.append("Wrapped the fragment in x:xmpmeta and rdf:RDF.")
            root = _try_parse(text)
    if root is None:
        _valid, error, position = validate(text)
        return None, changes, error, position

    if root.tag not in (f"{{{X_NS}}}xmpmeta", f"{{{RDF_NS}}}RDF"):
        wrapped = _wrap_fragment(text)
        if wrapped and wrapped != text:
            text = wrapped
            changes.append("Wrapped the root element in x:xmpmeta and rdf:RDF.")
            root = _try_parse(text)
    if root is None:
        _valid, error, position = validate(text)
        return None, changes, error, position

    register_packet_namespaces(text)
    ET.indent(root, space="  ")
    repaired = serialize(root)
    if not changes:
        changes.append("Packet was already well-formed; only reformatted.")
    return repaired, changes, None, None


def _find_child(parent: ET.Element, qname: str) -> ET.Element | None:
    return parent.find(qname)


def _set_text(parent: ET.Element, qname: str, text: str) -> ET.Element:
    element = _find_child(parent, qname)
    if element is None:
        element = ET.SubElement(parent, qname)
    element.text = text
    return element


def _remove_children(parent: ET.Element, namespace: str) -> None:
    for child in list(parent):
        if child.tag.startswith(f"{{{namespace}}}"):
            parent.remove(child)


def _set_alt(parent: ET.Element, qname: str, text: str, lang: str = "x-default") -> None:
    element = _find_child(parent, qname)
    if element is None:
        element = ET.SubElement(parent, qname)
    for child in list(element):
        element.remove(child)
    alt = ET.SubElement(element, f"{{{RDF_NS}}}Alt")
    li = ET.SubElement(alt, f"{{{RDF_NS}}}li")
    li.set(f"{{{XML_NS}}}lang", lang)
    li.text = text


def _set_bag(parent: ET.Element, qname: str, values: list[str]) -> None:
    element = _find_child(parent, qname)
    if element is None:
        element = ET.SubElement(parent, qname)
    for child in list(element):
        element.remove(child)
    bag = ET.SubElement(element, f"{{{RDF_NS}}}Bag")
    for value in values:
        li = ET.SubElement(bag, f"{{{RDF_NS}}}li")
        li.text = value


def _set_seq(parent: ET.Element, qname: str, values: list[str]) -> None:
    element = _find_child(parent, qname)
    if element is None:
        element = ET.SubElement(parent, qname)
    for child in list(element):
        element.remove(child)
    seq = ET.SubElement(element, f"{{{RDF_NS}}}Seq")
    for value in values:
        li = ET.SubElement(seq, f"{{{RDF_NS}}}li")
        li.text = value


def _bag_values(parent: ET.Element, qname: str) -> list[str]:
    element = _find_child(parent, qname)
    if element is None:
        return []
    return [(li.text or "").strip() for li in element.iter(f"{{{RDF_NS}}}li") if (li.text or "").strip()]


def _alt_value(parent: ET.Element, qname: str) -> str:
    element = _find_child(parent, qname)
    if element is None:
        return ""
    items = list(element.iter(f"{{{RDF_NS}}}li"))
    for li in items:
        if li.get(f"{{{XML_NS}}}lang") in (None, "x-default"):
            return (li.text or "").strip()
    return (items[0].text or "").strip() if items else ""


def _xml_safe(text: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text or "")


def _payload_props(payload: dict) -> dict[str, str]:
    compact = {
        key: payload[key]
        for key in (
            "id",
            "prompt",
            "code",
            "codeLanguage",
            "notes",
            "title",
            "author",
            "model",
            "tags",
            "custom",
            "createdAt",
            "app",
        )
        if key in payload and payload[key] not in ("", [], None)
    }
    props = {
        "Schema": SCHEMA_URI,
        "Payload": json.dumps(compact, ensure_ascii=False, separators=(",", ":")),
    }
    simple = {
        "Prompt": "prompt",
        "Code": "code",
        "CodeLanguage": "codeLanguage",
        "Notes": "notes",
        "Title": "title",
        "Author": "author",
        "Model": "model",
        "PayloadId": "id",
        "CreatedAt": "createdAt",
        "App": "app",
    }
    for xml_name, key in simple.items():
        value = payload.get(key)
        if isinstance(value, str) and value:
            props[xml_name] = _xml_safe(value)
    return props


def _mirror_standard_fields(desc: ET.Element, payload: dict) -> None:
    summary = payload.get("prompt") or payload.get("notes") or payload.get("title") or ""
    if summary and not _alt_value(desc, f"{{{DC_NS}}}description"):
        _set_alt(desc, f"{{{DC_NS}}}description", summary[:1000])
    if payload.get("title") and not _alt_value(desc, f"{{{DC_NS}}}title"):
        _set_alt(desc, f"{{{DC_NS}}}title", payload["title"])
    if payload.get("author") and not _bag_values(desc, f"{{{DC_NS}}}creator"):
        _set_seq(desc, f"{{{DC_NS}}}creator", [payload["author"]])
    tags = [tag for tag in payload.get("tags") or [] if tag]
    if tags:
        existing = _bag_values(desc, f"{{{DC_NS}}}subject")
        merged = list(dict.fromkeys([*existing, *tags]))
        _set_bag(desc, f"{{{DC_NS}}}subject", merged)
    if not _alt_value(desc, f"{{{XMP_NS}}}Label"):
        _set_text(desc, f"{{{XMP_NS}}}Label", "MetaForge payload")
    if tags and not _alt_value(desc, f"{{{PDF_NS}}}Keywords"):
        _set_text(desc, f"{{{PDF_NS}}}Keywords", ", ".join(tags))


def merge_payload(packet: str, payload: dict, mirror: bool = False) -> str:
    packet = (packet or "").strip()
    if packet:
        register_packet_namespaces(packet)
        root = parse(packet)
    else:
        root = create_root()

    rdf = _rdf_root(root, create=True)
    if rdf is None:
        raise ValueError("Could not find an rdf:RDF element in the XMP packet.")
    desc = _description(rdf)

    for description in rdf.findall(f"{{{RDF_NS}}}Description"):
        _remove_children(description, MF_NS)

    for name, value in _payload_props(payload).items():
        element = ET.SubElement(desc, f"{{{MF_NS}}}{name}")
        element.text = value

    tags = [tag for tag in payload.get("tags") or [] if tag]
    if tags:
        _set_bag(desc, f"{{{MF_NS}}}Tags", tags)

    if mirror:
        _mirror_standard_fields(desc, payload)

    return serialize(root)


def remove_payload(packet: str) -> str:
    if not packet or not packet.strip():
        return packet
    register_packet_namespaces(packet)
    root = parse(packet)
    for element in root.iter():
        for child in list(element):
            if child.tag.startswith(f"{{{MF_NS}}}"):
                element.remove(child)
    return serialize(root)


def extract_payload(packet: str) -> dict | None:
    if not packet or not packet.strip():
        return None
    try:
        register_packet_namespaces(packet)
        root = parse(packet)
    except ET.ParseError:
        return None

    for element in root.iter(f"{{{MF_NS}}}Payload"):
        raw = element.text or ""
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(data, dict):
            return _normalise(data)

    simple = {
        "Prompt": "prompt",
        "Code": "code",
        "CodeLanguage": "codeLanguage",
        "Notes": "notes",
        "Title": "title",
        "Author": "author",
        "Model": "model",
        "PayloadId": "id",
        "CreatedAt": "createdAt",
        "App": "app",
    }
    data: dict = {}
    for xml_name, key in simple.items():
        element = next(root.iter(f"{{{MF_NS}}}{xml_name}"), None)
        if element is not None and element.text:
            data[key] = element.text
    tags_element = next(root.iter(f"{{{MF_NS}}}Tags"), None)
    if tags_element is not None:
        data["tags"] = [li.text for li in tags_element.iter(f"{{{RDF_NS}}}li") if li.text]
    return _normalise(data) if data else None


def _normalise(data: dict) -> dict:
    def text(key: str) -> str:
        value = data.get(key, "")
        return value if isinstance(value, str) else str(value)

    tags = data.get("tags") or []
    if not isinstance(tags, list):
        tags = [tags]
    custom = data.get("custom") or []
    if not isinstance(custom, list):
        custom = []
    return {
        "id": text("id"),
        "prompt": text("prompt"),
        "code": text("code"),
        "codeLanguage": text("codeLanguage"),
        "notes": text("notes"),
        "title": text("title"),
        "author": text("author"),
        "model": text("model"),
        "tags": [str(tag) for tag in tags if str(tag).strip()],
        "custom": [
            {"key": str(item.get("key", "")), "value": str(item.get("value", ""))}
            for item in custom
            if isinstance(item, dict)
        ],
        "createdAt": text("createdAt"),
        "app": text("app") or "MetaForge",
    }


def namespaces(packet: str) -> list[dict]:
    found: dict[str, str] = {}
    try:
        for _event, (prefix, uri) in ET.iterparse(
            io.StringIO(packet), events=("start-ns",)
        ):
            if uri and uri not in found:
                found[uri] = prefix or ""
    except ET.ParseError:
        for match in re.finditer(r'xmlns:([A-Za-z_][\w.-]*)="([^"]+)"', packet):
            found.setdefault(match.group(2), match.group(1))
    return [
        {"prefix": prefix, "uri": uri}
        for uri, prefix in sorted(found.items(), key=lambda item: item[1])
    ]


def build_packet(payload: dict | None = None, core: dict | None = None) -> str:
    """Build a fresh packet, used for sidecar exports."""
    root = create_root()
    rdf = _rdf_root(root, create=True)
    assert rdf is not None
    desc = _description(rdf)
    core = core or {}
    if core.get("title"):
        _set_alt(desc, f"{{{DC_NS}}}title", core["title"])
    if core.get("subject"):
        _set_alt(desc, f"{{{DC_NS}}}subject", core["subject"])
    if core.get("description"):
        _set_alt(desc, f"{{{DC_NS}}}description", core["description"])
    if core.get("creator"):
        _set_seq(desc, f"{{{DC_NS}}}creator", [core["creator"]])
    keywords = core.get("keywords") or []
    if isinstance(keywords, str):
        keywords = [item.strip() for item in keywords.split(",") if item.strip()]
    if keywords:
        _set_bag(desc, f"{{{DC_NS}}}subject", list(keywords))
    packet = serialize(root)
    if payload:
        packet = merge_payload(packet, payload)
    return packet
