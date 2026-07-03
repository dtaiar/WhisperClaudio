# Architecture

WhisperClaudio is a private, fully local re-implementation of the Wispr Flow
dictation loop: **hold a hotkey → speak → release → polished text appears at
your cursor**, in any app. Nothing ever leaves your machine.

## What Wispr Flow actually does (research notes)

Wispr Flow's pipeline, pieced together from their own writing and third-party
teardowns, is a short assembly line:

| Stage | Wispr Flow | Where it runs |
|---|---|---|
| 1. Hotkey UX | Hold `fn` = push-to-talk; double-tap = hands-free toggle | local |
| 2. Capture | Mic audio + voice-activity detection to find speech start/stop | local |
| 3. ASR | Whisper-family speech model turns audio into raw words | **their cloud** |
| 4. Cleanup | An LLM strips "um"s, fixes punctuation/caps, repairs false starts ("no wait, make that…"), applies a personal dictionary and per-app tone | **their cloud** |
| 5. Insertion | Result is pasted at the cursor of the frontmost app via OS accessibility/paste | local |

Two supporting systems make it feel good:

- **Context awareness** — it knows the frontmost app (email vs Slack vs code
  editor) and formats accordingly, and it auto-learns names/jargon into a
  personal dictionary.
- **Latency budget** — the target is well under a second between key release
  and text landing, which is why they stream audio to the cloud *while* you
  speak instead of uploading a file at the end.

The privacy problem is stages 3–4: every word you dictate transits their
servers. There is no offline mode.

## The local mapping

Each cloud stage gets an on-device equivalent:

| Stage | WhisperClaudio | Implementation |
|---|---|---|
| 1. Hotkey | Hold-to-talk (default `right ctrl`) or press-to-toggle | macOS: Quartz `CGEventTap` (`macos_input.py`); elsewhere `pynput` (`hotkey.py`) |
| 2. Capture | 16 kHz mono capture while key is held; energy-based trim of leading/trailing silence | `sounddevice` (`audio.py`) |
| 3. ASR | `faster-whisper` (CTranslate2 Whisper) running locally; model files cached in `~/.cache` after first download, then fully offline | `transcriber.py` |
| 4. Cleanup | Deterministic rule pipeline: filler-word removal, false-start repair, personal dictionary, punctuation/caps/spacing fixes. Optional extra polish via a **local** Ollama model — still on-machine | `formatter.py` |
| 5. Insertion | Clipboard save → set → synthesize ⌘V / Ctrl+V → clipboard restore (with type-out fallback) | `injector.py` (Quartz `CGEventPost` on macOS, `pynput` elsewhere) |

### Why macOS input is hand-rolled

On macOS 26+, HIToolbox's Text Input
Services assert they run on the main dispatch queue. pynput's keyboard
listener calls them from its own thread (to map keycodes to characters) and
the process dies with `EXC_BREAKPOINT` in `dispatch_assert_queue_fail`.
`macos_input.py` therefore uses a listen-only `CGEventTap` that compares raw
virtual keycodes — no character mapping, no TSM — attached to the **main**
run loop (the one rumps' `NSApplication` runs), and posts paste/type events
with `CGEventPost`. The hold/toggle logic lives in a backend-agnostic state
machine in `hotkey.py`.

Supporting pieces:

- `config.py` — TOML config at `~/.config/whisperclaudio/config.toml`
  (hotkey, model size, device, language, dictionary, Ollama toggle).
- `history.py` — append-only JSONL log at
  `~/.local/share/whisperclaudio/history.jsonl` so past dictations are
  searchable. Local file, delete it any time; `history_enabled = false` turns
  it off entirely.
- `app.py` — the daemon that wires hotkey → recorder → transcriber →
  formatter → injector, doing transcription on a worker thread so the hotkey
  listener never blocks.
- `cli.py` — `whisperclaudio run` (daemon), `whisperclaudio menubar` (macOS
  menu bar app), `whisperclaudio transcribe f.wav` (one-shot file mode),
  `whisperclaudio history`, `whisperclaudio config`.
- `menubar.py` — the macOS face of the daemon: a rumps/PyObjC status item
  that mirrors daemon state (via `App(on_state=…)`) and offers pause/resume,
  last dictation, history, and config. `scripts/install-macos.sh` wraps it
  into a double-clickable `WhisperClaudio.app` (venv in
  `~/Library/Application Support/WhisperClaudio`, `LSUIElement` bundle in
  `/Applications`) so no terminal is ever needed.

```
            ┌───────────┐   hold    ┌──────────┐  16kHz wav  ┌──────────────┐
  keyboard ─► hotkey.py ├──────────►│ audio.py ├────────────►│transcriber.py│
            └───────────┘  release  └──────────┘             │faster-whisper│
                                                             └──────┬───────┘
                                                              raw text
            ┌─────────────┐  clean text  ┌──────────────┐           │
  your app ◄┤ injector.py │◄─────────────┤ formatter.py │◄──────────┘
            └─────────────┘   paste      └──────┬───────┘
                                                │
                                         ┌──────┴──────┐
                                         │ history.py  │ (local JSONL)
                                         └─────────────┘
```

## Deliberate trade-offs vs Wispr Flow

- **File-at-release instead of streaming ASR.** Wispr Flow streams to the
  cloud mid-utterance to hide network latency. Locally there is no network
  latency to hide; on Apple Silicon, `faster-whisper` `small` transcribes a
  10-second clip in well under a second, so transcribe-on-release is simpler
  and fast enough. If it ever isn't, the recorder already exposes chunked
  frames, so streaming is an internal change to `transcriber.py`.
- **Rules-first cleanup instead of LLM-first.** The deterministic formatter
  covers the highest-value fixes (fillers, false starts, dictionary,
  punctuation) with zero latency and total predictability. LLM polish exists
  but is opt-in and points at local Ollama only — there is deliberately no
  cloud API code path in this codebase.
- **No per-app tone (yet).** Frontmost-app detection is OS-specific and the
  win is small relative to the privacy/simplicity budget. The formatter takes
  a `context` argument so this can be added without restructuring.

## Privacy invariants

1. No module imports an HTTP client except the optional Ollama call, which is
   hard-coded to `localhost`.
2. Model weights are fetched once from Hugging Face on first run (or can be
   pre-seeded into the cache directory for a fully air-gapped install);
   inference is always local.
3. History and config are plain local files owned by the user.
