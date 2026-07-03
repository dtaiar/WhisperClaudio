"""The daemon: wires hotkey → recorder → transcriber → formatter → injector.

Transcription runs on a worker thread so the global hotkey listener never
blocks — you can start the next dictation while the previous one is still
being transcribed and pasted.

The daemon reports its state ("idle" / "recording" / "transcribing") through
an optional callback so a UI — like the macOS menu bar app — can mirror it.
"""

from __future__ import annotations

import sys
import threading
from typing import Callable

from . import history
from .audio import Recorder, duration_seconds, trim_silence
from .config import Config
from .formatter import format_text, ollama_polish
from .hotkey import HotkeyListener
from .injector import insert_text
from .transcriber import Transcriber


class App:
    def __init__(
        self,
        config: Config,
        on_state: Callable[[str], None] | None = None,
    ) -> None:
        self.config = config
        self.on_state = on_state
        self.paused = False
        self.last_text = ""
        self.recorder = Recorder()
        self.transcriber = Transcriber(
            model=config.model,
            device=config.device,
            compute_type=config.compute_type,
            language=config.language,
        )

    def _set_state(self, state: str) -> None:
        if self.on_state is not None:
            self.on_state(state)

    def _on_start(self) -> None:
        if self.paused:
            return
        print("● recording…", file=sys.stderr)
        self._set_state("recording")
        self.recorder.start()

    def _on_stop(self) -> None:
        if not self.recorder.recording:
            return
        audio = self.recorder.stop()
        print("○ transcribing…", file=sys.stderr)
        self._set_state("transcribing")
        threading.Thread(target=self._process, args=(audio,), daemon=True).start()

    def _process(self, audio) -> None:
        try:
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
            self.last_text = text
            print(f"  ✓ {text}", file=sys.stderr)
        finally:
            self._set_state("idle")

    def _listener(self) -> HotkeyListener:
        return HotkeyListener(
            key=self.config.hotkey,
            mode=self.config.hotkey_mode,
            on_start=self._on_start,
            on_stop=self._on_stop,
        )

    def load_model(self) -> None:
        from . import __version__

        print(
            f"whisperclaudio {__version__}: loading model {self.config.model!r} "
            "(first run downloads it, then it's cached locally)…",
            file=sys.stderr,
        )
        self.transcriber.load()

    def hotkey_hint(self) -> str:
        mode_hint = (
            "hold to talk, release to paste"
            if self.config.hotkey_mode == "hold"
            else "press to start, press again to paste"
        )
        return f"{self.config.hotkey} ({mode_hint})"

    def run(self) -> None:
        """Blocking terminal mode (`whisperclaudio run`)."""
        self.load_model()
        print(f"ready — {self.hotkey_hint()}. Ctrl+C to quit.", file=sys.stderr)
        self._listener().run()

    def start_background(self) -> None:
        """Non-blocking mode for UIs.

        The model loads on a worker thread; the hotkey hook starts
        non-blocking on the *calling* thread — on macOS that must be the main
        thread, where the event tap joins the UI's existing run loop.
        """

        def boot() -> None:
            self.load_model()
            self._set_state("idle")

        threading.Thread(target=boot, daemon=True).start()
        self._listener().start_nonblocking()
