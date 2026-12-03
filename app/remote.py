"""Optional Vercel Blob persistence for uploaded sessions.

Vercel Functions have an ephemeral filesystem. When a Blob store is connected
and its read/write token is available, session files are mirrored there so a
later request on a different instance can restore them.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

try:
    from vercel.blob import sync as blob
except Exception:  # pragma: no cover - the package is optional outside Vercel
    blob = None

PREFIX = "metaforge/sessions/"


def enabled() -> bool:
    if blob is None:
        return False
    return bool(
        os.environ.get("BLOB_READ_WRITE_TOKEN")
        or (os.environ.get("BLOB_STORE_ID") and os.environ.get("VERCEL_OIDC_TOKEN"))
    )


def status() -> str:
    return "blob" if enabled() else "local"


def _access() -> str:
    return "public" if os.environ.get("BLOB_ACCESS", "private").lower() == "public" else "private"


def session_prefix(session_id: str) -> str:
    return f"{PREFIX}{session_id}/"


def upload_bytes(
    pathname: str, data: bytes, content_type: str = "application/octet-stream"
) -> bool:
    if not enabled():
        return False
    try:
        blob.put_blob(
            pathname,
            data,
            access=_access(),
            content_type=content_type,
            add_random_suffix=False,
            allow_overwrite=True,
        )
        return True
    except Exception as exc:  # pragma: no cover - network/service dependent
        logger.warning("Vercel Blob upload failed for %s: %s", pathname, exc)
        return False


def upload_file(
    pathname: str, path: Path, content_type: str = "application/octet-stream"
) -> bool:
    if not enabled() or not path.is_file():
        return False
    try:
        with path.open("rb") as handle:
            blob.put_blob(
                pathname,
                handle,
                access=_access(),
                content_length=path.stat().st_size,
                content_type=content_type,
                add_random_suffix=False,
                allow_overwrite=True,
            )
        return True
    except Exception as exc:  # pragma: no cover - network/service dependent
        logger.warning("Vercel Blob upload failed for %s: %s", pathname, exc)
        return False


def download(pathname: str, destination: Path) -> bool:
    if not enabled():
        return False
    try:
        result = blob.get_blob(pathname, access=_access())
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(result.body)
        return True
    except Exception as exc:  # pragma: no cover - network/service dependent
        logger.warning("Vercel Blob download failed for %s: %s", pathname, exc)
        return False


def list_entries(prefix: str) -> list[tuple[str, datetime]]:
    if not enabled():
        return []
    try:
        return [(entry.pathname, entry.uploaded_at) for entry in blob.query_blobs(prefix=prefix)]
    except Exception as exc:  # pragma: no cover - network/service dependent
        logger.warning("Vercel Blob listing failed for %s: %s", prefix, exc)
        return []


def list_pathnames(prefix: str) -> list[str]:
    return [pathname for pathname, _uploaded_at in list_entries(prefix)]


def delete_prefix(prefix: str) -> None:
    names = list_pathnames(prefix)
    if not names:
        return
    try:
        for index in range(0, len(names), 1000):
            blob.delete_blob(names[index : index + 1000])
    except Exception as exc:  # pragma: no cover - network/service dependent
        logger.warning("Vercel Blob delete failed for %s: %s", prefix, exc)
