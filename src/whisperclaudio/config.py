"""Configuration: TOML file at ~/.config/whisperclaudio/config.toml."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG_TOML = """\
# WhisperClaudio configuration. Everything here stays on your machine.

# Hotkey that starts/stops recording.
# "hold" = record while held (push-to-talk), "toggle" = press to start, press to stop.
hotkey = "ctrl_r"
hotkey_mode = "hold"

# faster-whisper model size: tiny, base, small, medium, large-v3, distil-large-v3 ...
# Weights are downloaded once, cached locally, then used offline forever.
model = "small"
device = "auto"          # auto | cpu | cuda
compute_type = "auto"    # auto | int8 | float16 | ...
language = ""            # "" = autodetect, or e.g. "en", "pt"

# How text is inserted: "paste" (clipboard + Cmd/Ctrl-V, restores clipboard)
# or "type" (synthesizes keystrokes; slower but survives paste-blocking apps).
insert_mode = "paste"

# Keep a local JSONL log of dictations (delete or disable any time).
history_enabled = true

# Optional extra polish through a LOCAL Ollama model (http://localhost:11434).
# Off by default; the rule-based formatter alone is fast and deterministic.
ollama_enabled = false
ollama_model = "llama3.2"

# Personal dictionary: how the ASR tends to hear it -> how you spell it.
[dictionary]
# "figma" = "Figma"
# "cloud code" = "Claude Code"
"""


def config_dir() -> Path:
    base = os.environ.get("WHISPERCLAUDIO_CONFIG_DIR")
    if base:
        return Path(base)
    return Path.home() / ".config" / "whisperclaudio"


def data_dir() -> Path:
    base = os.environ.get("WHISPERCLAUDIO_DATA_DIR")
    if base:
        return Path(base)
    return Path.home() / ".local" / "share" / "whisperclaudio"


@dataclass
class Config:
    hotkey: str = "ctrl_r"
    hotkey_mode: str = "hold"  # hold | toggle
    model: str = "small"
    device: str = "auto"
    compute_type: str = "auto"
    language: str = ""
    insert_mode: str = "paste"  # paste | type
    history_enabled: bool = True
    ollama_enabled: bool = False
    ollama_model: str = "llama3.2"
    dictionary: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path | None = None) -> "Config":
        """Load config, writing the commented default file on first run."""
        path = path or config_dir() / "config.toml"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(DEFAULT_CONFIG_TOML)
        raw = tomllib.loads(path.read_text())
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in raw.items() if k in known})
