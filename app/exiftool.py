"""Thin, safe wrapper around the ExifTool command line binary."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Iterable

from .config import EXIFTOOL


class ExifToolError(RuntimeError):
    """Raised when ExifTool fails or is unavailable."""


def _run(args: list[str], timeout: int = 120) -> bytes:
    try:
        proc = subprocess.run(
            [EXIFTOOL, *args],
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:  # pragma: no cover - environment dependent
        raise ExifToolError(
            "ExifTool is not installed. Install it with "
            "`sudo apt-get install libimage-exiftool-perl` or see https://exiftool.org."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise ExifToolError("ExifTool timed out while processing the file.") from exc

    if proc.returncode != 0:
        message = (proc.stderr or proc.stdout).decode("utf-8", "replace").strip()
        raise ExifToolError(message or f"ExifTool exited with status {proc.returncode}")
    return proc.stdout


def version() -> str:
    try:
        return _run(["-ver"], timeout=15).decode("utf-8", "replace").strip()
    except ExifToolError:
        return "unavailable"


def read_json(path: Path) -> dict:
    """Read all metadata groups as a flat ``Group:Tag -> value`` mapping."""
    output = _run(
        [
            "-j",
            "-G1",
            "-a",
            "-s",
            "-m",
            "-api",
            "largefilesupport=1",
            str(path),
        ]
    )
    try:
        payload = json.loads(output.decode("utf-8", "replace") or "[]")
    except json.JSONDecodeError as exc:
        raise ExifToolError(f"Could not parse ExifTool output: {exc}") from exc
    return payload[0] if payload else {}


def read_xmp_packet(path: Path) -> bytes:
    return _run(["-b", "-XMP", "-m", str(path)])


def write_tags(
    path: Path,
    sets: Iterable[tuple[str, str | list[str]]],
    deletes: Iterable[str],
) -> str:
    args = ["-overwrite_original", "-m"]
    for tag, value in sets:
        values = value if isinstance(value, list) else [value]
        for item in values:
            args.append(f"-{tag}={item}")
    for tag in deletes:
        args.append(f"-{tag}=")
    args.append(str(path))
    output = _run(args)
    text = output.decode("utf-8", "replace").strip()
    if "0 image files updated" in text and "weren't updated" in text:
        raise ExifToolError(text)
    return text


def write_xmp_packet(path: Path, packet: str) -> str:
    fd, tmp_name = tempfile.mkstemp(suffix=".xmp", prefix="metaforge-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(packet)
        output = _run(["-overwrite_original", "-m", f"-XMP<={tmp_name}", str(path)])
    finally:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
    return output.decode("utf-8", "replace").strip()
