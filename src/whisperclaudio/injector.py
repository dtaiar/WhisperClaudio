"""Insert text at the cursor of whatever app is focused.

Default strategy mirrors Wispr Flow: put the text on the clipboard, synthesize
the platform paste chord, then restore the previous clipboard. A "type"
fallback synthesizes keystrokes for apps that block programmatic paste.

On macOS the key events are posted with Quartz (see macos_input.py for why
pynput is avoided there); elsewhere pynput does the synthesis.
"""

from __future__ import annotations

import sys
import time


def _paste_chord() -> None:
    if sys.platform == "darwin":
        from .macos_input import paste_chord

        paste_chord()
        return
    from pynput.keyboard import Controller, Key

    kb = Controller()
    with kb.pressed(Key.ctrl):
        kb.press("v")
        kb.release("v")


def _type_text(text: str) -> None:
    if sys.platform == "darwin":
        from .macos_input import type_text

        type_text(text)
        return
    from pynput.keyboard import Controller

    Controller().type(text)


def insert_text(text: str, mode: str = "paste") -> None:
    if not text:
        return
    if mode == "type":
        _type_text(text)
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
