"""Global hotkey listener: hold-to-talk or press-to-toggle."""

from __future__ import annotations

from typing import Callable


def _resolve_key(name: str):
    """Map a config string like 'ctrl_r' or 'f9' to a pynput key object."""
    from pynput.keyboard import Key, KeyCode

    if hasattr(Key, name):
        return getattr(Key, name)
    if len(name) == 1:
        return KeyCode.from_char(name)
    raise ValueError(
        f"Unknown hotkey {name!r}. Use a pynput Key name (ctrl_r, alt_l, f9, "
        "cmd_r, ...) or a single character."
    )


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
        self._listener = None

    def _matches(self, key) -> bool:
        target = _resolve_key(self.key_name)
        if key == target:
            return True
        # Modifier keys arrive as e.g. Key.ctrl_r but compare equal cross-side
        # in some layouts; also match by canonical form.
        return getattr(key, "value", None) == getattr(target, "value", object())

    def _press(self, key) -> None:
        if not self._matches(key):
            return
        if self.mode == "hold":
            if not self._active:
                self._active = True
                self.on_start()
        else:  # toggle
            self._active = not self._active
            (self.on_start if self._active else self.on_stop)()

    def _release(self, key) -> None:
        if self.mode != "hold" or not self._matches(key):
            return
        if self._active:
            self._active = False
            self.on_stop()

    def run(self) -> None:
        """Block, listening for the hotkey until interrupted."""
        from pynput.keyboard import Listener

        with Listener(on_press=self._press, on_release=self._release) as listener:
            self._listener = listener
            listener.join()
