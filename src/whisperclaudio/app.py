"""The daemon: wires hotkey → recorder → transcriber → formatter → injector.

Transcription runs on a worker thread so the global hotkey listener never
blocks — you can start the next dictation while the previous one is still
being transcribed and pasted.
"""

from __future__ import annotations

import sys
import threading

from . import history
from .audio import Recorder, duration_seconds, trim_silence
from .config import Config
from .formatter import format_text, ollama_polish
from .hotkey import HotkeyListener
from .injector import insert_text
from .transcriber import Transcriber


class App:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.recorder = Recorder()
        self.transcriber = Transcriber(
            model=config.model,
            device=config.device,
            compute_type=config.compute_type,
            language=config.language,
        )

    def _on_start(self) -> None:
        print("● recording…", file=sys.stderr)
        self.recorder.start()

    def _on_stop(self) -> None:
        audio = self.recorder.stop()
        print("○ transcribing…", file=sys.stderr)
        threading.Thread(target=self._process, args=(audio,), daemon=True).start()

    def _process(self, audio) -> None:
        audio = trim_silence(audio)
        if duration_seconds(audio) < 0.2:
            print("  (too short, ignored)", file=sys.stderr)
            return
        raw = self.transcriber.transcribe(audio)
        if not raw:
            print("  (no speech detected)", file=sys.stderr)
            return
        text = format_text(raw, dictionary=self.config.dictionary)
        if self.config.ollama_enabled:
            text = ollama_polish(text, self.config.ollama_model)
        insert_text(text, mode=self.config.insert_mode)
        if self.config.history_enabled:
            history.append(text, raw, duration_seconds(audio))
        print(f"  ✓ {text}", file=sys.stderr)

    def run(self) -> None:
        print(
            f"whisperclaudio: loading model {self.config.model!r} "
            "(first run downloads it, then it's cached locally)…",
            file=sys.stderr,
        )
        self.transcriber.load()
        mode_hint = (
            "hold to talk, release to paste"
            if self.config.hotkey_mode == "hold"
            else "press to start, press again to paste"
        )
        print(
            f"ready — {self.config.hotkey} ({mode_hint}). Ctrl+C to quit.",
            file=sys.stderr,
        )
        HotkeyListener(
            key=self.config.hotkey,
            mode=self.config.hotkey_mode,
            on_start=self._on_start,
            on_stop=self._on_stop,
        ).run()
