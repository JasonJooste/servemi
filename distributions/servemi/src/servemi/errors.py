"""The one exception commands raise to stop with a message and an exit code (R-INT-021 style codes)."""

from __future__ import annotations

from collections.abc import Sequence

EXIT_INTERNAL = 1
EXIT_INVALID = 2  # invalid input or usage
EXIT_MODEL = 3
EXIT_ENVIRONMENT = 4


class ServemiError(Exception):
    """A command fails: ``messages`` go to stderr, one per line, and the process exits with ``exit_code``."""

    def __init__(self, messages: str | Sequence[str], *, exit_code: int = EXIT_INVALID) -> None:
        self.messages = [messages] if isinstance(messages, str) else list(messages)
        self.exit_code = exit_code
        super().__init__("\n".join(self.messages))
