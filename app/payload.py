"""Payload model and helpers for embedding prompts/code in file metadata."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone

from pydantic import BaseModel, Field

from .config import MAX_PAYLOAD_BYTES


class CustomField(BaseModel):
    key: str = Field(default="", max_length=128)
    value: str = Field(default="", max_length=40000)


class Payload(BaseModel):
    id: str = Field(default="", max_length=64)
    prompt: str = Field(default="", max_length=200000)
    code: str = Field(default="", max_length=400000)
    codeLanguage: str = Field(default="", max_length=64)
    notes: str = Field(default="", max_length=100000)
    title: str = Field(default="", max_length=500)
    author: str = Field(default="", max_length=500)
    model: str = Field(default="", max_length=200)
    tags: list[str] = Field(default_factory=list)
    custom: list[CustomField] = Field(default_factory=list)
    createdAt: str = Field(default="", max_length=64)
    app: str = Field(default="MetaForge", max_length=64)


def prepare(payload: Payload) -> dict:
    data = payload.model_dump()
    data["id"] = data.get("id") or hashlib.sha1(
        f"{datetime.now(timezone.utc).isoformat()}{data.get('prompt','')}".encode()
    ).hexdigest()[:12]
    data["createdAt"] = data.get("createdAt") or datetime.now(timezone.utc).replace(
        microsecond=0
    ).isoformat()
    data["app"] = data.get("app") or "MetaForge"
    data["tags"] = list(dict.fromkeys(tag.strip() for tag in data.get("tags", []) if tag.strip()))
    data["custom"] = [
        {"key": item["key"].strip(), "value": item["value"]}
        for item in data.get("custom", [])
        if item.get("key", "").strip()
    ]
    for key in ("prompt", "code", "notes", "title", "author", "model", "codeLanguage"):
        data[key] = (data.get(key) or "").replace("\x00", "")
    size = len(json.dumps(data, ensure_ascii=False).encode("utf-8"))
    if size > MAX_PAYLOAD_BYTES:
        raise ValueError(
            f"Payload is {size // 1024} KB; the limit is {MAX_PAYLOAD_BYTES // 1024} KB."
        )
    return data


def fingerprint(data: dict | None) -> str:
    if not data:
        return ""
    meaningful = {
        key: data.get(key)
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
        )
    }
    raw = json.dumps(meaningful, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def summary(data: dict | None) -> str:
    if not data:
        return ""
    for key in ("title", "prompt", "notes", "code"):
        value = (data.get(key) or "").strip()
        if value:
            return re.sub(r"\s+", " ", value)[:400]
    return ""


def custom_properties(data: dict) -> dict[str, str]:
    """Flat key/value pairs used by Office and ODF custom properties."""
    props = {"MetaForge.Payload": json.dumps(data, ensure_ascii=False, separators=(",", ":"))}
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
    for prop, key in simple.items():
        value = data.get(key)
        if isinstance(value, str) and value:
            props[f"MetaForge.{prop}"] = value
    if data.get("tags"):
        props["MetaForge.Tags"] = ", ".join(data["tags"])
    return props


def from_custom_properties(props: dict[str, str]) -> dict | None:
    raw = props.get("MetaForge.Payload")
    if raw:
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                return data
        except (json.JSONDecodeError, TypeError):
            pass
    data: dict = {}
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
    for prop, key in simple.items():
        value = props.get(f"MetaForge.{prop}")
        if value:
            data[key] = value
    if props.get("MetaForge.Tags"):
        data["tags"] = [tag.strip() for tag in props["MetaForge.Tags"].split(",") if tag.strip()]
    return data or None
