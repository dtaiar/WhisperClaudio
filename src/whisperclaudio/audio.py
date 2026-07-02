"""Microphone capture and silence trimming.

Records 16 kHz mono float32 (what Whisper expects) while the hotkey is held,
then trims leading/trailing silence with a simple energy gate so the model
never wastes time on dead air.
"""

from __future__ import annotations

import threading

import numpy as np

SAMPLE_RATE = 16_000


class Recorder:
    """Start/stop microphone capture; returns a mono float32 numpy array."""

    def __init__(self, sample_rate: int = SAMPLE_RATE) -> None:
        self.sample_rate = sample_rate
        self._frames: list[np.ndarray] = []
        self._stream = None
        self._lock = threading.Lock()

    @property
    def recording(self) -> bool:
        return self._stream is not None

    def start(self) -> None:
        if self._stream is not None:
            return
        import sounddevice as sd  # imported lazily so tests run without audio hardware

        self._frames = []

        def callback(indata, _frames, _time, _status) -> None:
            with self._lock:
                self._frames.append(indata[:, 0].copy())

        self._stream = sd.InputStream(
            samplerate=self.sample_rate,
            channels=1,
            dtype="float32",
            callback=callback,
        )
        self._stream.start()

    def stop(self) -> np.ndarray:
        if self._stream is None:
            return np.zeros(0, dtype=np.float32)
        self._stream.stop()
        self._stream.close()
        self._stream = None
        with self._lock:
            frames, self._frames = self._frames, []
        if not frames:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(frames)


def trim_silence(
    audio: np.ndarray,
    sample_rate: int = SAMPLE_RATE,
    threshold: float = 0.01,
    frame_ms: int = 30,
    padding_ms: int = 150,
) -> np.ndarray:
    """Cut leading/trailing silence, keeping `padding_ms` around the speech."""
    if audio.size == 0:
        return audio
    frame = max(1, sample_rate * frame_ms // 1000)
    n_frames = len(audio) // frame
    if n_frames == 0:
        return audio
    rms = np.sqrt(
        np.mean(audio[: n_frames * frame].reshape(n_frames, frame) ** 2, axis=1)
    )
    loud = np.flatnonzero(rms > threshold)
    if loud.size == 0:
        return np.zeros(0, dtype=audio.dtype)
    pad = sample_rate * padding_ms // 1000
    start = max(0, loud[0] * frame - pad)
    end = min(len(audio), (loud[-1] + 1) * frame + pad)
    return audio[start:end]


def duration_seconds(audio: np.ndarray, sample_rate: int = SAMPLE_RATE) -> float:
    return len(audio) / sample_rate
