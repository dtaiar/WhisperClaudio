"""The hold/toggle state machine, exercised without any OS keyboard hook."""

import pytest

from whisperclaudio.hotkey import HotkeyListener


def make(mode: str):
    events: list[str] = []
    listener = HotkeyListener(
        key="ctrl_r",
        mode=mode,
        on_start=lambda: events.append("start"),
        on_stop=lambda: events.append("stop"),
    )
    return listener, events


def test_hold_press_release():
    listener, events = make("hold")
    listener.press()
    listener.release()
    assert events == ["start", "stop"]


def test_hold_repeated_press_does_not_restart():
    # macOS delivers key autorepeat; extra presses while held must be ignored.
    listener, events = make("hold")
    listener.press()
    listener.press()
    listener.release()
    assert events == ["start", "stop"]


def test_hold_release_without_press_is_noop():
    listener, events = make("hold")
    listener.release()
    assert events == []


def test_toggle_cycles():
    listener, events = make("toggle")
    listener.press()  # start
    listener.release()  # ignored in toggle mode
    listener.press()  # stop
    listener.press()  # start again
    assert events == ["start", "stop", "start"]


def test_invalid_mode_rejected():
    with pytest.raises(ValueError):
        HotkeyListener("ctrl_r", "double-tap", lambda: None, lambda: None)
