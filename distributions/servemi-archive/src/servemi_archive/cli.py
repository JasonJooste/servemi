"""The ``servemi-archive`` command: ``publish`` and ``serve`` (R-FUNC-REPO-005)."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from servemi.errors import EXIT_INTERNAL, EXIT_INVALID, ServemiError


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="servemi-archive", description="Publish tested packages and serve the archive."
    )
    parser.add_argument("--version", action="store_true", help="print the version and exit")
    commands = parser.add_subparsers(dest="command")
    publish = commands.add_parser("publish", help="add tested distributables to the archive")
    publish.add_argument("distributables", nargs="+", type=Path, help="files in the dist/ of a package run")
    publish.add_argument(
        "--archive", type=Path, help="the archive directory (default: the archive_dir setting)"
    )
    serve = commands.add_parser(
        "serve", help="write a compose file for nginx and print the command to start it"
    )
    serve.add_argument(
        "--archive", type=Path, help="the archive directory (default: the archive_dir setting)"
    )
    serve.add_argument("--port", type=int, default=8080)
    return parser


def _archive_dir(given: Path | None) -> tuple[Path, Path]:
    """The archive directory and ServeMI's cache directory, from the settings when not given."""
    from servemi.config.startup import load_settings

    settings = load_settings().settings
    return (given if given is not None else settings.archive_dir), settings.cache_dir


def main(argv: Sequence[str] | None = None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as exit_:
        return exit_.code if isinstance(exit_.code, int) else EXIT_INVALID
    if args.version:
        from servemi import __version__

        print(f"servemi-archive {__version__}")
        return 0
    if args.command is None:
        parser.print_help(sys.stderr)
        return EXIT_INVALID
    try:
        archive, cache = _archive_dir(args.archive)
        if args.command == "publish":
            from servemi_archive.publish import publish

            for item in publish(args.distributables, archive, cache=cache):
                print(
                    f"published {item.distributable} "
                    f"({item.artifacts_added} artifact(s) mirrored, {item.artifacts_present} already there)"
                )
            return 0
        from servemi_archive.serve import write_server_files

        compose, command = write_server_files(archive, args.port)
        print(f"wrote {compose}\nstart it with: {command}")
        return 0
    except ServemiError as error:
        for message in error.messages:
            sys.stderr.write(f"servemi-archive: {message}\n")
        return error.exit_code
    except Exception as error:  # noqa: BLE001 - one line, not a traceback
        sys.stderr.write(f"servemi-archive: internal error: {type(error).__name__}: {error}\n")
        return EXIT_INTERNAL


if __name__ == "__main__":
    sys.exit(main())
