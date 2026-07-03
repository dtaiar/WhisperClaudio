"""Global hotkey listener: hold-to-talk or press-to-toggle.

The hold/toggle state machine lives here and is backend-agnostic. The actual
key hook is platform-specific:

- macOS: a Quartz CGEventTap (`macos_input.py`). pynput is deliberately NOT
  used on macOS — its listener calls Text Input Services from a background
  thread, which macOS 26+ kills with a dispatch-queue assertion (SIGTRAP).
- Linux/Windows: pynput.
"""

from __future__ import annotations

import sys
from typing import Callable


class HotkeyListener:
    """Fires on_start when dictation should begin and on_stop when it ends.

    mode="hold":   press starts recording, release stops it (push-to-talk).
    mode="toggle": first press starts, second press stops (hands-free).
    """

    def __init__(
        self,
        key: str,
        mode: str,
        on_start: Callable[[], None],
        on_stop: Callable[[], None],
    ) -> None:
        if mode not in ("hold", "toggle"):
            raise ValueError(f"hotkey_mode must be 'hold' or 'toggle', got {mode!r}")
        self.key_name = key
        self.mode = mode
        self.on_start = on_start
        self.on_stop = on_stop
        self._active = False

    # -- state machine (backend calls these; unit-testable without any OS hook)

    def press(self) -> None:
        if self.mode == "hold":
            if not self._active:
                self._active = True
                self.on_start()
        else:  # toggle
            self._active = not self._active
            (self.on_start if self._active else self.on_stop)()

    def release(self) -> None:
        if self.mode == "hold" and self._active:
            self._active = False
            self.on_stop()

    # -- backends

    def run(self) -> None:
        """Block on the current thread, listening until interrupted."""
        if sys.platform == "darwin":
            from .macos_input import EventTap

            EventTap(self.key_name, self.press, self.release).run()
        else:
            self._pynput_listener().join()

    def start_nonblocking(self) -> None:
        """For UI apps. On macOS this MUST be called from the main thread."""
        if sys.platform == "darwin":
            from .macos_input import EventTap

            EventTap(self.key_name, self.press, self.release).attach_to_main_runloop()
        else:
            self._pynput_listener()

    def _pynput_listener(self):
        from pynput.keyboard import Key, KeyCode, Listener

        if hasattr(Key, self.key_name):
            target = getattr(Key, self.key_name)
        elif len(self.key_name) == 1:
            target = KeyCode.from_char(self.key_name)
        else:
            raise ValueError(
                f"Unknown hotkey {self.key_name!r}. Use a pynput Key name "
                "(ctrl_r, alt_l, f9, ...) or a single character."
            )

        def matches(key) -> bool:
            return key == target or (
                getattr(key, "value", None) == getattr(target, "value", object())
            )

        listener = Listener(
            on_press=lambda key: self.press() if matches(key) else None,
            on_release=lambda key: self.release() if matches(key) else None,
        )
        listener.start()
        return listener
