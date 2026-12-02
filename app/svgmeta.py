"""XMP embedding for SVG files, which ExifTool cannot write."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from . import xmp

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")


def read_svg_xmp(path: Path) -> str:
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return ""
    for metadata in root.iter(f"{{{SVG_NS}}}metadata"):
        for child in metadata:
            if child.tag == f"{{{xmp.X_NS}}}xmpmeta":
                return xmp.serialize(child)
    return ""


def write_svg_xmp(path: Path, packet: str) -> None:
    xmp.register_packet_namespaces(packet)
    packet_root = ET.fromstring(packet)
    if packet_root.tag == f"{{{xmp.RDF_NS}}}RDF":
        wrapper = ET.Element(f"{{{xmp.X_NS}}}xmpmeta")
        wrapper.append(packet_root)
        packet_root = wrapper
    elif packet_root.tag != f"{{{xmp.X_NS}}}xmpmeta":
        raise ValueError("XMP packet root must be x:xmpmeta or rdf:RDF.")

    tree = ET.parse(path)
    root = tree.getroot()
    metadata = root.find(f"{{{SVG_NS}}}metadata")
    if metadata is None:
        metadata = ET.Element(f"{{{SVG_NS}}}metadata")
        root.insert(0, metadata)
    for child in list(metadata):
        if child.tag == f"{{{xmp.X_NS}}}xmpmeta":
            metadata.remove(child)
    metadata.append(packet_root)
    tree.write(path, encoding="utf-8", xml_declaration=True)
