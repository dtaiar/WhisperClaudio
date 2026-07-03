"""Insert text at the cursor of whatever app is focused.

Default strategy mirrors Wispr Flow: put the text on the clipboard, synthesize
the platform paste chord, then restore the previous clipboard. A "type"
fallback synthesizes keystrokes for apps that block programmatic paste.

macOS runs entirely on Quartz + pbcopy/pbpaste (see macos_input.py) — pynput
and pyperclip are not even installed there, because both can end up calling
AppKit/Text Input Services from worker threads, which macOS 26+ forbids.
Linux/Windows use pynput + pyperclip.
"""

from __future__ import annotations

import sys
import time


def _clipboard_get() -> str | None:
    if sys.platform == "darwin":
        from .macos_input import get_clipboard

        return get_clipboard()
    import pyperclip

    try:
        return pyperclip.paste()
    except Exception:
        return None


def _clipboard_set(text: str) -> None:
    if sys.platform == "darwin":
        from .macos_input import set_clipboard

        set_clipboard(text)
        return
    import pyperclip

    pyperclip.copy(text)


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

    previous = _clipboard_get()
    _clipboard_set(text)
    time.sleep(0.05)  # let the clipboard settle before the paste chord
    _paste_chord()
    if previous is not None:
        time.sleep(0.2)  # target app must read the clipboard before we restore
        _clipboard_set(previous)
