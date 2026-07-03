# WhisperClaudio

Private, fully local push-to-talk dictation — a Wispr Flow you own.

Hold a key, speak, release: your words appear at the cursor of whatever app
you're in, cleaned up (fillers stripped, "no wait, make that…" corrections
applied, your personal dictionary respected). Unlike Wispr Flow, **no audio or
text ever leaves your machine** — speech recognition runs locally via
[faster-whisper](https://github.com/SYSTRAN/faster-whisper).

See [ARCHITECTURE.md](ARCHITECTURE.md) for the research on how Wispr Flow
works and how each cloud stage maps to a local one here.

## Install as a Mac app (recommended)

One command, from a clone of this repo:

```bash
./scripts/install-macos.sh
```

That builds **WhisperClaudio.app** in `/Applications` — a menu bar app
(🎙 in the menu bar, no Dock icon) with its own private Python environment
under `~/Library/Application Support/WhisperClaudio`. Then:

1. Launch **WhisperClaudio** from Applications or Spotlight.
2. Grant the two permissions macOS asks for — **Microphone** and
   **Accessibility/Input Monitoring** (that's what enables the global hotkey
   and pasting at your cursor, same as Wispr Flow) — and relaunch.
3. Hold **right Ctrl** anywhere, speak, release.

The menu bar icon shows what's happening (🔴 recording, ✍️ transcribing,
⏸ paused) and gives you pause/resume, your last dictation, history, and the
config file. Add it to Login Items (System Settings → General → Login Items)
to have it always on. Re-run the installer any time to update.

**Updating:** always `git pull` before re-running the installer — the
installer builds whatever is checked out, and the app's private environment
persists between runs, so an un-pulled repo reinstalls the old code.

**Troubleshooting:** the app writes its log to
`~/Library/Logs/WhisperClaudio.log`, starting with its version number so you
can confirm what's actually running. If the 🎙 never appears, check there —
the usual cause is missing Input Monitoring/Accessibility permission, and the
app will tell you so both in the log and in an alert dialog.

## Install as a CLI (any platform)

Requires Python 3.10+ and a working microphone.

```bash
pip install .            # or: pip install -e ".[dev]" for development
whisperclaudio           # start the push-to-talk daemon in the terminal
```

Linux: needs an X11/Wayland session for the global hotkey, `xclip` or
`wl-clipboard` for pasting, and PortAudio (`apt install libportaudio2`).

## Use

First run downloads the Whisper model (~500 MB for `small`) into the local
Hugging Face cache — the macOS installer offers to pre-download it — and
after that it works fully offline. Hold **right Ctrl** (configurable), speak,
release: text is transcribed, cleaned, and pasted at your cursor.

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
