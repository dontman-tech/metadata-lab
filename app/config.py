import os
from pathlib import Path

APP_NAME = "MetaForge"
APP_VERSION = "1.0.0"

DATA_DIR = Path(os.environ.get("METAFORGE_DATA_DIR", "/tmp/metaforge")).resolve()
_DEFAULT_UPLOAD_MB = "4" if os.environ.get("VERCEL") else "100"
MAX_UPLOAD_BYTES = int(
    float(os.environ.get("METAFORGE_MAX_UPLOAD_MB", _DEFAULT_UPLOAD_MB)) * 1024 * 1024
)
MAX_XMP_BYTES = int(float(os.environ.get("METAFORGE_MAX_XMP_MB", "4")) * 1024 * 1024)
MAX_PAYLOAD_BYTES = int(float(os.environ.get("METAFORGE_MAX_PAYLOAD_KB", "1024")) * 1024)
MAX_TAG_EDITS = 400
SESSION_TTL_HOURS = int(os.environ.get("METAFORGE_TTL_HOURS", "12"))
EXIFTOOL = os.environ.get("METAFORGE_EXIFTOOL", "exiftool")
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:12000",
    "http://127.0.0.1:12000",
]
