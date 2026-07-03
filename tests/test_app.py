"""Daemon state machine, with the hardware/model boundaries mocked out."""

import numpy as np
import pytest

from whisperclaudio import app as app_module
from whisperclaudio.app import App
from whisperclaudio.audio import SAMPLE_RATE
from whisperclaudio.config import Config


class FakeRecorder:
    def __init__(self):
        self.recording = False

    def start(self):
        self.recording = True

    def stop(self):
        self.recording = False
        t = np.linspace(0, 1.0, SAMPLE_RATE, dtype=np.float32)
        return (0.5 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setenv("WHISPERCLAUDIO_DATA_DIR", str(tmp_path))
    states: list[str] = []
    a = App(Config(), on_state=states.append)
    a.states = states
    a.recorder = FakeRecorder()
    monkeypatch.setattr(a.transcriber, "transcribe", lambda audio: "um hello world")
    inserted: list[tuple[str, str]] = []
    monkeypatch.setattr(
        app_module, "insert_text", lambda text, mode: inserted.append((text, mode))
    )
    a.inserted = inserted
    return a


def _run_cycle(a: App) -> None:
    a._on_start()
    # call _process synchronously instead of via the worker thread
    audio = a.recorder.stop()
    a._process(audio)


def test_full_cycle_formats_and_inserts(app):
    _run_cycle(app)
    assert app.inserted == [("Hello world", "paste")]
    assert app.last_text == "Hello world"
    assert app.states == ["recording", "idle"]


def test_history_written(app, tmp_path):
    from whisperclaudio import history

    _run_cycle(app)
    entries = history.read_all()
    assert len(entries) == 1
    assert entries[0]["text"] == "Hello world"
    assert entries[0]["raw"] == "um hello world"


def test_paused_ignores_hotkey(app):
    app.paused = True
    app._on_start()
    assert app.recorder.recording is False
    assert app.states == []


def test_stop_without_start_is_noop(app):
    app._on_stop()
    assert app.states == []


def test_state_resets_to_idle_even_on_error(app, monkeypatch):
    monkeypatch.setattr(
        app.transcriber, "transcribe", lambda audio: (_ for _ in ()).throw(RuntimeError)
    )
    app._on_start()
    audio = app.recorder.stop()
    with pytest.raises(RuntimeError):
        app._process(audio)
    assert app.states[-1] == "idle"
