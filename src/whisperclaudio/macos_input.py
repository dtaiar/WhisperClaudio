"""macOS keyboard input via Quartz, avoiding pynput entirely.

Why this module exists: on macOS 26+, HIToolbox's Text Input Services assert
they are called from the main dispatch queue. pynput's keyboard listener maps
keycodes to characters through those APIs from its own background thread,
which crashes the process with EXC_BREAKPOINT in dispatch_assert_queue_fail.

So on macOS we do the minimal thing ourselves with a CGEventTap: compare raw
virtual keycodes (no character mapping, no TSM calls) and post synthetic
events for pasting. The tap is attached to the main run loop — the one rumps'
NSApplication already runs — so every callback is main-thread by construction.
"""

from __future__ import annotations

import sys
import time
from typing import Callable

assert sys.platform == "darwin", "macos_input is darwin-only"

import Quartz  # pyobjc-framework-Quartz, pulled in by the [macos] extra

# Virtual keycodes (kVK_*) for the hotkeys we support, by pynput-style name.
KEYCODES: dict[str, int] = {
    "ctrl_l": 59, "ctrl_r": 62, "ctrl": 59,
    "shift_l": 56, "shift_r": 60, "shift": 56,
    "alt_l": 58, "alt_r": 61, "alt": 58,
    "cmd_l": 55, "cmd_r": 54, "cmd": 55,
    "fn": 63, "caps_lock": 57, "space": 49,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97,
    "f7": 98, "f8": 100, "f9": 101, "f10": 109, "f11": 103, "f12": 111,
    "f13": 105, "f14": 107, "f15": 113, "f16": 106, "f17": 64,
    "f18": 79, "f19": 80, "f20": 90,
    # ANSI layout letters/digits, for single-character hotkeys
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7,
    "c": 8, "v": 9, "b": 11, "q": 12, "w": 13, "e": 14, "r": 15,
    "y": 16, "t": 17, "o": 31, "u": 32, "i": 34, "p": 35, "l": 37,
    "j": 38, "k": 40, "n": 45, "m": 46,
    "1": 18, "2": 19, "3": 20, "4": 21, "5": 23, "6": 22, "7": 26,
    "8": 28, "9": 25, "0": 29,
}

# Modifier keys arrive as flagsChanged events; the flag tells press vs release.
MODIFIER_MASKS: dict[int, int] = {
    59: Quartz.kCGEventFlagMaskControl, 62: Quartz.kCGEventFlagMaskControl,
    56: Quartz.kCGEventFlagMaskShift, 60: Quartz.kCGEventFlagMaskShift,
    58: Quartz.kCGEventFlagMaskAlternate, 61: Quartz.kCGEventFlagMaskAlternate,
    55: Quartz.kCGEventFlagMaskCommand, 54: Quartz.kCGEventFlagMaskCommand,
    63: Quartz.kCGEventFlagMaskSecondaryFn,
    57: Quartz.kCGEventFlagMaskAlphaShift,
}

VK_ANSI_V = 9


def resolve_keycode(name: str) -> int:
    try:
        return KEYCODES[name]
    except KeyError:
        raise ValueError(
            f"Unknown hotkey {name!r} for macOS. Supported: modifiers "
            "(ctrl_r, alt_l, cmd_r, fn, ...), f1–f20, letters and digits."
        ) from None


class EventTap:
    """A listen-only CGEventTap that fires callbacks for one keycode."""

    def __init__(
        self, key_name: str, on_press: Callable[[], None], on_release: Callable[[], None]
    ) -> None:
        self.keycode = resolve_keycode(key_name)
        self.on_press = on_press
        self.on_release = on_release
        self._pressed = False
        self._tap = None

    def _callback(self, _proxy, event_type, event, _refcon):
        if event_type == Quartz.kCGEventTapDisabledByTimeout:
            Quartz.CGEventTapEnable(self._tap, True)
            return event
        keycode = Quartz.CGEventGetIntegerValueField(
            event, Quartz.kCGKeyboardEventKeycode
        )
        if keycode != self.keycode:
            return event
        if event_type == Quartz.kCGEventFlagsChanged:
            mask = MODIFIER_MASKS.get(self.keycode, 0)
            pressed = bool(Quartz.CGEventGetFlags(event) & mask)
        elif event_type == Quartz.kCGEventKeyDown:
            if Quartz.CGEventGetIntegerValueField(
                event, Quartz.kCGKeyboardEventAutorepeat
            ):
                return event  # holding a key must not re-trigger
            pressed = True
        elif event_type == Quartz.kCGEventKeyUp:
            pressed = False
        else:
            return event
        if pressed and not self._pressed:
            self._pressed = True
            self.on_press()
        elif not pressed and self._pressed:
            self._pressed = False
            self.on_release()
        return event

    def _create(self):
        mask = (
            Quartz.CGEventMaskBit(Quartz.kCGEventKeyDown)
            | Quartz.CGEventMaskBit(Quartz.kCGEventKeyUp)
            | Quartz.CGEventMaskBit(Quartz.kCGEventFlagsChanged)
        )
        self._tap = Quartz.CGEventTapCreate(
            Quartz.kCGSessionEventTap,
            Quartz.kCGHeadInsertEventTap,
            Quartz.kCGEventTapOptionListenOnly,
            mask,
            self._callback,
            None,
        )
        if self._tap is None:
            raise PermissionError(
                "Could not create the keyboard event tap. Grant WhisperClaudio "
                "Input Monitoring and Accessibility permission in System "
                "Settings → Privacy & Security, then relaunch."
            )
        return Quartz.CFMachPortCreateRunLoopSource(None, self._tap, 0)

    def attach(self, run_loop) -> None:
        source = self._create()
        Quartz.CFRunLoopAddSource(run_loop, source, Quartz.kCFRunLoopCommonModes)
        Quartz.CGEventTapEnable(self._tap, True)

    def attach_to_main_runloop(self) -> None:
        """For UI apps (rumps): piggyback on the existing main run loop."""
        self.attach(Quartz.CFRunLoopGetMain())

    def run(self) -> None:
        """For the terminal daemon: own the current thread's run loop."""
        self.attach(Quartz.CFRunLoopGetCurrent())
        Quartz.CFRunLoopRun()


def _post(event) -> None:
    Quartz.CGEventPost(Quartz.kCGSessionEventTap, event)


def paste_chord() -> None:
    """Synthesize Cmd+V without pynput."""
    down = Quartz.CGEventCreateKeyboardEvent(None, VK_ANSI_V, True)
    up = Quartz.CGEventCreateKeyboardEvent(None, VK_ANSI_V, False)
    Quartz.CGEventSetFlags(down, Quartz.kCGEventFlagMaskCommand)
    Quartz.CGEventSetFlags(up, Quartz.kCGEventFlagMaskCommand)
    _post(down)
    _post(up)


def get_clipboard() -> str | None:
    """Read the clipboard via pbpaste — subprocess, so thread-safe by design."""
    import subprocess

    try:
        result = subprocess.run(["pbpaste"], capture_output=True, timeout=5)
        return result.stdout.decode("utf-8", errors="replace")
    except Exception:
        return None


def set_clipboard(text: str) -> None:
    import subprocess

    subprocess.run(["pbcopy"], input=text.encode("utf-8"), timeout=5, check=False)


def type_text(text: str, chunk: int = 20) -> None:
    """Type unicode text directly; layout-independent, no TSM involved."""
    for i in range(0, len(text), chunk):
        piece = text[i : i + chunk]
        down = Quartz.CGEventCreateKeyboardEvent(None, 0, True)
        Quartz.CGEventKeyboardSetUnicodeString(down, len(piece), piece)
        _post(down)
        up = Quartz.CGEventCreateKeyboardEvent(None, 0, False)
        Quartz.CGEventKeyboardSetUnicodeString(up, len(piece), piece)
        _post(up)
        time.sleep(0.005)
