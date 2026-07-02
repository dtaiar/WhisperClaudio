from pathlib import Path

from whisperclaudio import history


def test_append_and_read(tmp_path: Path):
    path = tmp_path / "history.jsonl"
    history.append("Hello world", "um hello world", 1.5, path=path)
    history.append("Second one", "second one", 2.0, path=path)
    entries = history.read_all(path)
    assert len(entries) == 2
    assert entries[0]["text"] == "Hello world"
    assert entries[0]["raw"] == "um hello world"
    assert entries[1]["audio_seconds"] == 2.0


def test_read_missing_file(tmp_path: Path):
    assert history.read_all(tmp_path / "nope.jsonl") == []
