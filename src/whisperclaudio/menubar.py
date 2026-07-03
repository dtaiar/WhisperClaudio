"""macOS menu bar app: the no-terminal way to run WhisperClaudio.

A rumps (PyObjC) status item shows what the daemon is doing —
🎙 idle, 🔴 recording, ✍️ transcribing, ⏸ paused, ⏳ loading — and offers
pause/resume, the last dictation, history, and the config file, while the
normal hotkey pipeline runs on background threads.
"""

from __future__ import annotations

import subprocess
import sys

from .app import App
from .config import Config, config_dir
from .history import history_path

ICONS = {
    "loading": "⏳",
    "idle": "🎙",
    "recording": "🔴",
    "transcribing": "✍️",
    "paused": "⏸",
}


def main() -> int:
    if sys.platform != "darwin":
        print("the menu bar app is macOS-only; use `whisperclaudio run`", file=sys.stderr)
        return 1
    try:
        import rumps
    except ImportError:
        print(
            'menu bar support is not installed: pip install "whisperclaudio[macos]"',
            file=sys.stderr,
        )
        return 1

    config = Config.load()

    class MenuBar(rumps.App):
        def __init__(self) -> None:
            super().__init__(ICONS["loading"], quit_button="Quit WhisperClaudio")
            self.status_item = rumps.MenuItem("Loading model…")
            self.status_item.set_callback(None)
            self.last_item = rumps.MenuItem("Last: —")
            self.last_item.set_callback(None)
            self.pause_item = rumps.MenuItem("Pause dictation", callback=self.toggle_pause)
            self.menu = [
                self.status_item,
                self.last_item,
                None,
                self.pause_item,
                rumps.MenuItem("Open config", callback=self.open_config),
                rumps.MenuItem("Open history", callback=self.open_history),
                None,
            ]
            self.app = App(config, on_state=self.on_state)
            self.app.start_background()

        def on_state(self, state: str) -> None:
            if self.app.paused and state == "idle":
                state = "paused"
            self.title = ICONS.get(state, ICONS["idle"])
            if state == "idle":
                self.status_item.title = f"Listening — {self.app.hotkey_hint()}"
                if self.app.last_text:
                    text = self.app.last_text
                    self.last_item.title = (
                        f"Last: {text[:60]}…" if len(text) > 60 else f"Last: {text}"
                    )
            elif state == "recording":
                self.status_item.title = "Recording…"
            elif state == "transcribing":
                self.status_item.title = "Transcribing…"
            elif state == "paused":
                self.status_item.title = "Paused"

        def toggle_pause(self, item) -> None:
            self.app.paused = not self.app.paused
            item.title = "Resume dictation" if self.app.paused else "Pause dictation"
            self.on_state("idle")

        def open_config(self, _item) -> None:
            subprocess.run(["open", str(config_dir() / "config.toml")], check=False)

        def open_history(self, _item) -> None:
            path = history_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch(exist_ok=True)
            subprocess.run(["open", str(path)], check=False)

    MenuBar().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
