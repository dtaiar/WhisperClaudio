"""Insert text at the cursor of whatever app is focused.

Default strategy mirrors Wispr Flow: put the text on the clipboard, synthesize
the platform paste chord (Cmd+V on macOS, Ctrl+V elsewhere), then restore the
previous clipboard. A "type" fallback synthesizes keystrokes for apps that
block programmatic paste.
"""

from __future__ import annotations

import sys
import time


def _paste_chord():
    from pynput.keyboard import Controller, Key

    kb = Controller()
    modifier = Key.cmd if sys.platform == "darwin" else Key.ctrl
    with kb.pressed(modifier):
        kb.press("v")
        kb.release("v")


def insert_text(text: str, mode: str = "paste") -> None:
    if not text:
        return
    if mode == "type":
        from pynput.keyboard import Controller

        Controller().type(text)
        return

    import pyperclip

    try:
        previous = pyperclip.paste()
    except Exception:
        previous = None
    pyperclip.copy(text)
    time.sleep(0.05)  # let the clipboard settle before the paste chord
    _paste_chord()
    if previous is not None:
        time.sleep(0.2)  # target app must read the clipboard before we restore
        pyperclip.copy(previous)
