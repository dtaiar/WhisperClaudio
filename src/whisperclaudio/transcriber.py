"""Local speech-to-text via faster-whisper (CTranslate2 Whisper).

Model weights are downloaded once into the local Hugging Face cache and used
offline from then on. Audio never leaves the process.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np


class Transcriber:
    def __init__(
        self,
        model: str = "small",
        device: str = "auto",
        compute_type: str = "auto",
        language: str = "",
    ) -> None:
        self.model_name = model
        self.device = device
        self.compute_type = compute_type
        self.language = language or None
        self._model = None

    def load(self) -> None:
        """Load (and on first run, download) the model. Idempotent."""
        if self._model is not None:
            return
        from faster_whisper import WhisperModel

        self._model = WhisperModel(
            self.model_name, device=self.device, compute_type=self.compute_type
        )

    def transcribe(self, audio: "np.ndarray | str | Path") -> str:
        """Transcribe a 16 kHz mono float32 array or an audio file path."""
        self.load()
        if isinstance(audio, np.ndarray) and audio.size == 0:
            return ""
        if isinstance(audio, Path):
            audio = str(audio)
        segments, _info = self._model.transcribe(
            audio,
            language=self.language,
            vad_filter=True,
            beam_size=5,
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
