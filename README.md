# WhisperClaudio

Private, fully local push-to-talk dictation — a Wispr Flow you own.

Hold a key, speak, release: your words appear at the cursor of whatever app
you're in, cleaned up (fillers stripped, "no wait, make that…" corrections
applied, your personal dictionary respected). Unlike Wispr Flow, **no audio or
text ever leaves your machine** — speech recognition runs locally via
[faster-whisper](https://github.com/SYSTRAN/faster-whisper).

See [ARCHITECTURE.md](ARCHITECTURE.md) for the research on how Wispr Flow
works and how each cloud stage maps to a local one here.

## Install

Requires Python 3.10+ and a working microphone.

```bash
pip install .
# or for development:
pip install -e ".[dev]"
```

macOS: grant your terminal **Microphone** and **Accessibility** permission
(System Settings → Privacy & Security) — Accessibility is what lets the app
listen for the global hotkey and synthesize the paste keystroke, exactly like
Wispr Flow asks for.

Linux: needs an X11/Wayland session for the global hotkey, `xclip` or
`wl-clipboard` for pasting, and PortAudio (`apt install libportaudio2`).

## Use

```bash
whisperclaudio            # start the daemon
```

First run downloads the Whisper model (~500 MB for `small`) into the local
Hugging Face cache; after that it works fully offline. Then:

1. Hold **right Ctrl** (configurable) and speak.
2. Release. Text is transcribed, cleaned, and pasted at your cursor.

Other commands:

```bash
whisperclaudio transcribe memo.m4a   # one-shot file transcription
whisperclaudio transcribe memo.m4a --raw
whisperclaudio history -n 20         # recent dictations (local JSONL)
whisperclaudio config                # where the config file lives
```

## Configure

`~/.config/whisperclaudio/config.toml` (created on first run, fully
commented). The interesting knobs:

```toml
hotkey = "ctrl_r"        # any pynput key name: f9, alt_r, cmd_r, ...
hotkey_mode = "hold"     # "hold" = push-to-talk, "toggle" = hands-free
model = "small"          # tiny/base/small/medium/large-v3 — bigger = better + slower
language = ""            # "" autodetects; pin to "en" for a speed win
insert_mode = "paste"    # "type" if an app blocks programmatic paste
history_enabled = true   # local log; set false for no trace at all

[dictionary]             # how the model hears it -> how you spell it
"figma" = "Figma"
"cloud code" = "Claude Code"
```

Optional: set `ollama_enabled = true` to add a grammar-polish pass through a
local [Ollama](https://ollama.com) model. This talks only to
`localhost:11434` — there is no cloud code path anywhere in this project.

## Development

```bash
pip install -e ".[dev]"
pytest
```

The test suite covers the formatter, config, history, and silence trimming
without needing audio hardware.
