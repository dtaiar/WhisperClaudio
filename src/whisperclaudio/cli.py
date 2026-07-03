"""Command-line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, history
from .config import Config, config_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="whisperclaudio",
        description="Private, fully local push-to-talk dictation.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("run", help="start the dictation daemon (default)")

    sub.add_parser("menubar", help="start the macOS menu bar app")

    p_file = sub.add_parser("transcribe", help="transcribe an audio file to stdout")
    p_file.add_argument("file", type=Path)
    p_file.add_argument("--raw", action="store_true", help="skip the formatter")

    p_hist = sub.add_parser("history", help="show recent dictations")
    p_hist.add_argument("-n", type=int, default=10, help="entries to show")

    sub.add_parser("config", help="print the config file path")

    args = parser.parse_args(argv)
    command = args.command or "run"

    if command == "config":
        print(config_dir() / "config.toml")
        return 0

    if command == "history":
        for entry in history.read_all()[-args.n :]:
            print(f"[{entry['ts']}] {entry['text']}")
        return 0

    if command == "menubar":
        from .menubar import main as menubar_main

        return menubar_main()

    config = Config.load()

    if command == "transcribe":
        from .formatter import format_text
        from .transcriber import Transcriber

        transcriber = Transcriber(
            model=config.model,
            device=config.device,
            compute_type=config.compute_type,
            language=config.language,
        )
        raw = transcriber.transcribe(args.file)
        print(raw if args.raw else format_text(raw, dictionary=config.dictionary))
        return 0

    # run
    from .app import App

    try:
        App(config).run()
    except KeyboardInterrupt:
        print("\nbye", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
