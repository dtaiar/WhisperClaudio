import numpy as np

from whisperclaudio.audio import SAMPLE_RATE, duration_seconds, trim_silence


def _tone(seconds: float, amplitude: float = 0.5) -> np.ndarray:
    t = np.linspace(0, seconds, int(SAMPLE_RATE * seconds), dtype=np.float32)
    return (amplitude * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def _silence(seconds: float) -> np.ndarray:
    return np.zeros(int(SAMPLE_RATE * seconds), dtype=np.float32)


def test_trims_leading_and_trailing_silence():
    audio = np.concatenate([_silence(1.0), _tone(0.5), _silence(1.0)])
    trimmed = trim_silence(audio)
    # ~0.5s of tone + up to 150ms padding on each side
    assert 0.4 <= duration_seconds(trimmed) <= 0.9


def test_all_silence_becomes_empty():
    assert trim_silence(_silence(1.0)).size == 0


def test_empty_input():
    assert trim_silence(np.zeros(0, dtype=np.float32)).size == 0


def test_speech_content_preserved():
    tone = _tone(0.5)
    audio = np.concatenate([_silence(0.5), tone, _silence(0.5)])
    trimmed = trim_silence(audio)
    # The loud section must survive intact somewhere in the trimmed output.
    assert np.abs(trimmed).max() == np.abs(tone).max()
