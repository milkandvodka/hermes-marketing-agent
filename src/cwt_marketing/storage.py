from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "output"


def timestamp_id(prefix: str = "run") -> str:
    return f"{prefix}-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}"


def write_json(path: Path, value: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, indent=2, ensure_ascii=False, default=str) + "\n"
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    return path


def read_json(path: Path) -> Any:
    with path.open(encoding="utf-8-sig") as handle:
        return json.load(handle)


def write_markdown(path: Path, title: str, body: str, properties: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    frontmatter = ["---"]
    for key, value in properties.items():
        if isinstance(value, list):
            frontmatter.append(f"{key}:")
            frontmatter.extend(f"  - {item}" for item in value)
        else:
            rendered = str(value).replace('"', '\\"')
            frontmatter.append(f'{key}: "{rendered}"')
    frontmatter.extend(["---", "", f"# {title}", "", body.rstrip(), ""])
    path.write_text("\n".join(frontmatter), encoding="utf-8")
    return path
