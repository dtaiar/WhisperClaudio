"""Text cleanup: the local stand-in for Wispr Flow's cloud LLM polish.

A deterministic rule pipeline handles the highest-value fixes — filler words,
false starts ("no wait, make that…"), a personal dictionary, punctuation and
capitalisation — with zero latency. An optional extra pass through a *local*
Ollama model can be enabled in config; there is intentionally no cloud code
path here.
"""

from __future__ import annotations

import json
import re
import urllib.request

FILLERS = ("um", "uhm", "uh", "erm", "er", "hmm", "mmm")
_FILLER_RE = re.compile(
    r"(?<![\w'])(?:" + "|".join(FILLERS) + r")(?![\w'])[,.]?\s*", re.IGNORECASE
)

# "…send it Tuesday, no wait, Wednesday" -> the clause before the marker goes.
_CORRECTION_MARKERS = ("no wait", "scratch that", "i mean", "actually no")
_CORRECTION_RE = re.compile(
    r"[^.!?,]*[,.]?\s*(?:" + "|".join(_CORRECTION_MARKERS) + r")[,.]?\s*",
    re.IGNORECASE,
)

_SENTENCE_START_RE = re.compile(r"(^|[.!?]\s+)([a-z])")


def remove_fillers(text: str) -> str:
    return _FILLER_RE.sub("", text)


def apply_corrections(text: str) -> str:
    """Drop the clause a speaker explicitly retracted."""
    return _CORRECTION_RE.sub("", text)


def apply_dictionary(text: str, dictionary: dict[str, str]) -> str:
    for heard, wanted in dictionary.items():
        text = re.sub(
            r"(?<![\w'])" + re.escape(heard) + r"(?![\w'])",
            wanted,
            text,
            flags=re.IGNORECASE,
        )
    return text


def tidy(text: str) -> str:
    """Repair spacing/casing damage left by the removals above."""
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.!?;:])", r"\1", text)  # no space before punctuation
    text = re.sub(r"([,.!?;:])(?=\w)", r"\1 ", text)  # space after punctuation
    text = re.sub(r"([,.!?;:])[,.;:]+", r"\1", text)  # ",," from removals
    text = re.sub(r"^[,.;:\s]+", "", text)  # can't start with punctuation
    text = _SENTENCE_START_RE.sub(lambda m: m.group(1) + m.group(2).upper(), text)
    text = re.sub(r"(?<![\w'])i(?=[' ]|$)", "I", text)
    return text.strip()


def format_text(
    text: str,
    dictionary: dict[str, str] | None = None,
    context: str | None = None,  # reserved for future per-app tone
) -> str:
    if not text:
        return ""
    text = remove_fillers(text)
    text = apply_corrections(text)
    if dictionary:
        text = apply_dictionary(text, dictionary)
    return tidy(text)


def ollama_polish(text: str, model: str, timeout: float = 15.0) -> str:
    """Optional extra pass through a local Ollama instance (localhost only).

    Falls back to the input text on any failure — dictation must never be
    lost because a polish step hiccuped.
    """
    if not text:
        return text
    prompt = (
        "Clean up this dictated text. Fix grammar and punctuation only; do not "
        "add, remove, or reorder ideas. Reply with the cleaned text and nothing "
        f"else.\n\n{text}"
    )
    payload = json.dumps(
        {"model": model, "prompt": prompt, "stream": False}
    ).encode()
    req = urllib.request.Request(
        "http://localhost:11434/api/generate",  # local only, by design
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            polished = json.loads(resp.read()).get("response", "").strip()
        return polished or text
    except Exception:
        return text
