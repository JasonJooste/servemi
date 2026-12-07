"""Command line of the POC package: `poc-echo serve --stdio`."""

import sys

from poc_echo._serve import serve_stdio


def main() -> None:
    if sys.argv[1:] != ["serve", "--stdio"]:
        print("usage: poc-echo serve --stdio", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(serve_stdio())
