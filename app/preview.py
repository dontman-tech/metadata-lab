"""Extract a lightweight text preview from documents."""

from __future__ import annotations

import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .formats import FormatInfo


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _xml_text(data: bytes, paragraph_tags: set[str], text_tags: set[str]) -> str:
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return ""
    lines: list[str] = []
    for element in root.iter():
        if _local(element.tag) in paragraph_tags:
            parts = []
            if (element.text or "").strip():
                parts.append(element.text)
            parts.extend(
                (child.text or "")
                for child in element.iter()
                if child is not element
                and _local(child.tag) in text_tags
                and (child.text or "").strip()
            )
            if parts:
                lines.append(" ".join(parts).strip())
    if not lines:
        lines = [
            (element.text or "").strip()
            for element in root.iter()
            if _local(element.tag) in text_tags and (element.text or "").strip()
        ]
    return "\n".join(lines)


def _pdf_text(path: Path, limit: int) -> tuple[str, int]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    pages = len(reader.pages)
    chunks: list[str] = []
    for page in reader.pages[:5]:
        try:
            chunks.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n\n".join(chunk.strip() for chunk in chunks if chunk.strip())[:limit], pages


def extract_text(path: Path, fmt: FormatInfo, limit: int = 20000) -> str:
    family = fmt.family
    try:
        if family == "pdf":
            return _pdf_text(path, limit)[0]
        if family == "ooxml":
            with zipfile.ZipFile(path) as archive:
                if fmt.key == "docx":
                    return _xml_text(
                        archive.read("word/document.xml"), {"p"}, {"t"}
                    )[:limit]
                if fmt.key == "xlsx":
                    names = [name for name in archive.namelist() if name.endswith("sharedStrings.xml")]
                    chunks = [_xml_text(archive.read(name), {"si"}, {"t"}) for name in names]
                    return "\n".join(chunk for chunk in chunks if chunk)[:limit]
                if fmt.key == "pptx":
                    slides = sorted(
                        name
                        for name in archive.namelist()
                        if re.fullmatch(r"ppt/slides/slide\d+\.xml", name)
                    )
                    chunks = [_xml_text(archive.read(name), {"p"}, {"t"}) for name in slides]
                    return "\n\n".join(chunk for chunk in chunks if chunk)[:limit]
            return ""
        if family == "odf":
            with zipfile.ZipFile(path) as archive:
                return _xml_text(
                    archive.read("content.xml"), {"p", "h"}, {"span"}
                )[:limit]
        if family == "svg":
            return ""
    except Exception:
        return ""
    return ""


def pdf_page_count(path: Path) -> int:
    try:
        from pypdf import PdfReader

        return len(PdfReader(str(path)).pages)
    except Exception:
        return 0
