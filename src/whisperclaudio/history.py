"""Local dictation history: append-only JSONL you can grep or delete."""

from __future__ import annotations

import json
import time
from pathlib import Path

from .config import data_dir


def history_path() -> Path:
    return data_dir() / "history.jsonl"


def append(text: str, raw: str, duration_s: float, path: Path | None = None) -> None:
    path = path or history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "text": text,
        "raw": raw,
        "audio_seconds": round(duration_s, 2),
    }
    with path.open("a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_all(path: Path | None = None) -> list[dict]:
    path = path or history_path()
    if not path.exists():
        return []
    entries = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line:
            entries.append(json.loads(line))
    return entries
