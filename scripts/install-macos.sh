#!/bin/bash
# WhisperClaudio macOS installer.
#
# Run from a clone of this repo:   ./scripts/install-macos.sh
#
# What it does (all local, all under your user account):
#   1. Creates a Python virtualenv in ~/Library/Application Support/WhisperClaudio
#   2. Installs whisperclaudio (with menu bar support) into it
#   3. Assembles a double-clickable WhisperClaudio.app in /Applications
#      (falls back to ~/Applications if /Applications isn't writable)
#   4. Optionally pre-downloads the Whisper model so first launch is instant
#
# Re-run any time to update; it rebuilds in place.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SUPPORT_DIR="$HOME/Library/Application Support/WhisperClaudio"
VENV="$SUPPORT_DIR/venv"

if [[ "$(uname)" != "Darwin" ]]; then
    echo "This installer is for macOS." >&2
    exit 1
fi

PYTHON="$(command -v python3.12 || command -v python3.11 || command -v python3.10 || command -v python3)"
if ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "Python 3.10+ required (found $("$PYTHON" --version)). brew install python3" >&2
    exit 1
fi

echo "▸ Creating virtualenv in $VENV"
mkdir -p "$SUPPORT_DIR"
"$PYTHON" -m venv "$VENV"

echo "▸ Installing whisperclaudio (this pulls faster-whisper; a minute or two)"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet "$REPO_DIR[macos]"

APPS_DIR="/Applications"
[[ -w "$APPS_DIR" ]] || { APPS_DIR="$HOME/Applications"; mkdir -p "$APPS_DIR"; }
APP="$APPS_DIR/WhisperClaudio.app"

echo "▸ Building $APP"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>              <string>WhisperClaudio</string>
    <key>CFBundleDisplayName</key>       <string>WhisperClaudio</string>
    <key>CFBundleIdentifier</key>        <string>local.whisperclaudio.app</string>
    <key>CFBundleVersion</key>           <string>0.2.0</string>
    <key>CFBundleShortVersionString</key><string>0.2.0</string>
    <key>CFBundlePackageType</key>       <string>APPL</string>
    <key>CFBundleExecutable</key>        <string>WhisperClaudio</string>
    <key>LSUIElement</key>               <true/>
    <key>NSMicrophoneUsageDescription</key>
    <string>WhisperClaudio records your voice while the hotkey is held and transcribes it locally. Audio never leaves this Mac.</string>
</dict>
</plist>
PLIST

cat > "$APP/Contents/MacOS/WhisperClaudio" <<LAUNCHER
#!/bin/bash
# Logs land in ~/Library/Logs/WhisperClaudio.log — check there if anything
# misbehaves (Console.app also shows it).
LOG="\$HOME/Library/Logs/WhisperClaudio.log"
mkdir -p "\$(dirname "\$LOG")"
echo "--- \$(date) launching WhisperClaudio" >> "\$LOG"
exec "$VENV/bin/whisperclaudio" menubar >> "\$LOG" 2>&1
LAUNCHER
chmod +x "$APP/Contents/MacOS/WhisperClaudio"

read -r -p "▸ Pre-download the Whisper model now so first launch is instant? [Y/n] " reply
if [[ ! "${reply:-}" =~ ^[Nn] ]]; then
    "$VENV/bin/python" - <<'PY'
from whisperclaudio.config import Config
from whisperclaudio.transcriber import Transcriber

c = Config.load()
print(f"  downloading/caching model {c.model!r}…")
Transcriber(model=c.model, device=c.device, compute_type=c.compute_type).load()
print("  done — cached locally, offline from here on.")
PY
fi

cat <<DONE

✅ Installed: $APP

Next steps (one-time):
  1. Open WhisperClaudio from Applications (or Spotlight). A 🎙 appears in the menu bar.
  2. macOS will prompt for permissions — grant both, then relaunch the app:
       • Microphone            (to hear you)
       • Accessibility / Input Monitoring
         (System Settings → Privacy & Security — needed for the global
          hotkey and for pasting text at your cursor)
  3. Hold right-Ctrl anywhere, speak, release. Text appears at your cursor.

Start at login: System Settings → General → Login Items → “+” → WhisperClaudio.
Settings live in: ~/.config/whisperclaudio/config.toml (menu → Open config)
DONE
