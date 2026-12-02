"""Format capability matrix, tag writability rules and integrity checks."""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
import xml.etree.ElementTree as ET

from . import exiftool


class ValidationError(RuntimeError):
    pass


@dataclass(frozen=True)
class FormatInfo:
    key: str
    label: str
    family: str
    mime: str
    xmp_read: bool
    xmp_write: bool
    xmp_note: str | None
    tag_engine: str
    tag_write: bool
    office_props: bool
    payload_storage: str
    preview: str


_IMAGE_TYPES = {
    "JPEG": ("jpeg", "JPEG image", "image/jpeg"),
    "PNG": ("png", "PNG image", "image/png"),
    "WEBP": ("webp", "WebP image", "image/webp"),
    "TIFF": ("tiff", "TIFF image", "image/tiff"),
    "GIF": ("gif", "GIF image", "image/gif"),
    "AVIF": ("avif", "AVIF image", "image/avif"),
    "HEIC": ("heic", "HEIC image", "image/heic"),
    "HEIF": ("heif", "HEIF image", "image/heif"),
    "JP2": ("jp2", "JPEG 2000 image", "image/jp2"),
    "JPEG 2000": ("jp2", "JPEG 2000 image", "image/jp2"),
    "JXL": ("jxl", "JPEG XL image", "image/jxl"),
}

_OOXML_TYPES = {
    "DOCX": ("docx", "Word document"),
    "DOCM": ("docx", "Word macro document"),
    "DOTX": ("docx", "Word template"),
    "XLSX": ("xlsx", "Excel workbook"),
    "XLSM": ("xlsx", "Excel macro workbook"),
    "XLTX": ("xlsx", "Excel template"),
    "PPTX": ("pptx", "PowerPoint presentation"),
    "PPTM": ("pptx", "PowerPoint macro presentation"),
    "POTX": ("pptx", "PowerPoint template"),
}

_ODF_TYPES = {
    "ODT": ("odt", "OpenDocument text"),
    "ODS": ("ods", "OpenDocument spreadsheet"),
    "ODP": ("odp", "OpenDocument presentation"),
    "ODG": ("odg", "OpenDocument drawing"),
}

_EXT_FALLBACK = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
    ".tif": "TIFF",
    ".tiff": "TIFF",
    ".gif": "GIF",
    ".avif": "AVIF",
    ".heic": "HEIC",
    ".heif": "HEIF",
    ".jp2": "JP2",
    ".jxl": "JXL",
    ".pdf": "PDF",
    ".svg": "SVG",
    ".docx": "DOCX",
    ".docm": "DOCM",
    ".dotx": "DOTX",
    ".xlsx": "XLSX",
    ".xlsm": "XLSM",
    ".xltx": "XLTX",
    ".pptx": "PPTX",
    ".pptm": "PPTM",
    ".potx": "POTX",
    ".odt": "ODT",
    ".ods": "ODS",
    ".odp": "ODP",
    ".odg": "ODG",
}


def _info(file_type: str, ext: str) -> FormatInfo:
    file_type = (file_type or "").upper()
    if file_type in _IMAGE_TYPES:
        key, label, mime = _IMAGE_TYPES[file_type]
        return FormatInfo(
            key=key,
            label=label,
            family="image",
            mime=mime,
            xmp_read=True,
            xmp_write=True,
            xmp_note=None,
            tag_engine="exiftool",
            tag_write=True,
            office_props=False,
            payload_storage="xmp",
            preview="image",
        )
    if file_type == "PDF":
        return FormatInfo(
            key="pdf",
            label="PDF document",
            family="pdf",
            mime="application/pdf",
            xmp_read=True,
            xmp_write=True,
            xmp_note=None,
            tag_engine="exiftool",
            tag_write=True,
            office_props=False,
            payload_storage="xmp",
            preview="pdf",
        )
    if file_type == "SVG":
        return FormatInfo(
            key="svg",
            label="SVG image",
            family="svg",
            mime="image/svg+xml",
            xmp_read=True,
            xmp_write=True,
            xmp_note="XMP is embedded in the SVG <metadata> element.",
            tag_engine="none",
            tag_write=False,
            office_props=False,
            payload_storage="xmp",
            preview="image",
        )
    if file_type in _OOXML_TYPES:
        key, label = _OOXML_TYPES[file_type]
        return FormatInfo(
            key=key,
            label=label,
            family="ooxml",
            mime="application/vnd.openxmlformats-officedocument."
            + ("wordprocessingml.document" if key == "docx" else "spreadsheetml.sheet" if key == "xlsx" else "presentationml.presentation"),
            xmp_read=False,
            xmp_write=False,
            xmp_note="Office files store properties in docProps, not an XMP packet. Edit them below or export an XMP sidecar.",
            tag_engine="office",
            tag_write=False,
            office_props=True,
            payload_storage="ooxml",
            preview="text",
        )
    if file_type in _ODF_TYPES:
        key, label = _ODF_TYPES[file_type]
        return FormatInfo(
            key=key,
            label=label,
            family="odf",
            mime="application/vnd.oasis.opendocument." + {"odt": "text", "ods": "spreadsheet", "odp": "presentation", "odg": "graphics"}[key],
            xmp_read=False,
            xmp_write=False,
            xmp_note="OpenDocument files store metadata in meta.xml, not an XMP packet. Edit them below or export an XMP sidecar.",
            tag_engine="office",
            tag_write=False,
            office_props=True,
            payload_storage="odf",
            preview="text",
        )
    return FormatInfo(
        key="other",
        label="File",
        family="other",
        mime="application/octet-stream",
        xmp_read=False,
        xmp_write=False,
        xmp_note="This format does not support embedded XMP.",
        tag_engine="exiftool",
        tag_write=False,
        office_props=False,
        payload_storage="none",
        preview="none",
    )


def detect(path: Path, meta: dict | None = None, filename: str | None = None) -> FormatInfo:
    meta = meta or {}
    file_type = str(meta.get("File:FileType") or "").strip()
    if not file_type:
        ext = Path(filename or path).suffix.lower()
        file_type = _EXT_FALLBACK.get(ext, "")
    if file_type.upper() == "SVG":
        file_type = "SVG"
    return _info(file_type, Path(filename or path).suffix.lower())


WRITABLE_EXACT = {
    "EXIF",
    "IFD0",
    "IFD1",
    "IFD2",
    "ExifIFD",
    "GPS",
    "InteropIFD",
    "SubIFD",
    "IPTC",
    "PDF",
    "PNG",
    "GIF",
    "RIFF",
    "QuickTime",
    "Photoshop",
    "XMP",
}
WRITABLE_PREFIXES = ("XMP-",)
READ_ONLY_GROUPS = {"System", "ExifTool", "ZIP", "Composite", "File", "ICC_Profile", "XML"}
BLOCKED_NAMES = {
    "PreviewImage",
    "ThumbnailImage",
    "JpgFromRaw",
    "OtherImage",
    "Directory",
    "FileSize",
    "FileModifyDate",
    "FileAccessDate",
    "FileInodeChangeDate",
    "FilePermissions",
    "SourceFile",
    "ExifToolVersion",
    "XMPToolkit",
}
BLOCKED_NAME_PARTS = ("History", "DerivedFrom", "Versions", "Thumbnails")


def tag_group(tag: str) -> str:
    return tag.split(":", 1)[0] if ":" in tag else ""


def tag_name(tag: str) -> str:
    return tag.split(":", 1)[1] if ":" in tag else tag


def valid_tag_syntax(tag: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_-]+:[A-Za-z0-9_-]+", tag or ""))


def is_editable(tag: str, fmt: FormatInfo, binary: bool = False) -> bool:
    if not fmt.tag_write or binary or not valid_tag_syntax(tag):
        return False
    group = tag_group(tag)
    name = tag_name(tag)
    if group in READ_ONLY_GROUPS or group not in WRITABLE_EXACT and not group.startswith(WRITABLE_PREFIXES):
        return False
    if name in BLOCKED_NAMES or any(part in name for part in BLOCKED_NAME_PARTS):
        return False
    return True


def capability_matrix() -> list[dict]:
    from dataclasses import asdict

    types = [
        "JPEG",
        "PNG",
        "WEBP",
        "TIFF",
        "GIF",
        "AVIF",
        "HEIC",
        "PDF",
        "SVG",
        "DOCX",
        "XLSX",
        "PPTX",
        "ODT",
        "ODS",
        "ODP",
    ]
    return [asdict(_info(file_type, "")) for file_type in types]


def validate_file(path: Path, fmt: FormatInfo) -> None:
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ValidationError(f"Output file is missing: {exc}") from exc
    if size <= 0:
        raise ValidationError("Output file is empty.")

    if fmt.family == "image":
        try:
            from PIL import Image

            with Image.open(path) as image:
                image.verify()
            return
        except Exception:
            # Pillow lacks support for some formats (HEIC/AVIF/JXL); fall back to ExifTool.
            try:
                exiftool.read_json(path)
                return
            except exiftool.ExifToolError as exc:
                raise ValidationError(f"Image failed validation: {exc}") from exc
    if fmt.family == "pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(str(path))
            if len(reader.pages) < 1:
                raise ValidationError("PDF has no readable pages.")
            return
        except ValidationError:
            raise
        except Exception as exc:
            raise ValidationError(f"PDF failed validation: {exc}") from exc
    if fmt.family == "svg":
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as exc:
            raise ValidationError(f"SVG failed validation: {exc}") from exc
        if not root.tag.endswith("svg"):
            raise ValidationError("SVG root element is missing.")
        return
    if fmt.family in ("ooxml", "odf"):
        try:
            with zipfile.ZipFile(path) as archive:
                bad = archive.testzip()
                if bad:
                    raise ValidationError(f"Archive entry is corrupt: {bad}")
                names = set(archive.namelist())
        except zipfile.BadZipFile as exc:
            raise ValidationError(f"Archive failed validation: {exc}") from exc
        required = "[Content_Types].xml" if fmt.family == "ooxml" else "mimetype"
        if required not in names:
            raise ValidationError(f"Archive is missing {required}.")
        return
    return
