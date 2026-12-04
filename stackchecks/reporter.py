"""Human-readable table output (the JSON path lives in the CLI).

Colors come from ANSI escapes and are enabled only when the stream is a TTY
(or when the caller forces them on). ``NO_COLOR`` (https://no-color.org) and
the CLI's ``--no-color`` always win. ``--json`` output never contains colors.
"""

from __future__ import annotations

import os
import sys
from typing import TextIO

from .models import CheckResult

_GREEN = "\x1b[32m"
_RED = "\x1b[31m"
_DIM = "\x1b[2m"
_RESET = "\x1b[0m"

_PASS_MARK, _FAIL_MARK = "✅", "❌"
_PASS_ASCII, _FAIL_ASCII = "OK", "!!"  # fallback for non-UTF-8 output streams
_HEADERS = ("STATUS", "TYPE", "TARGET", "DETAILS", "TIME", "ERROR")
_MAX_TARGET_WIDTH = 40
_MAX_DETAILS_WIDTH = 30


def colors_enabled(stream: TextIO) -> bool:
    """True when ANSI colors make sense for ``stream``.

    TTY detection plus the ``NO_COLOR`` convention; wrapped or non-standard
    streams without ``isatty`` are treated as non-colored.
    """
    if os.environ.get("NO_COLOR"):
        return False
    try:
        return bool(stream.isatty())
    except Exception:
        return False


def format_duration(ms: float) -> str:
    """Sub-second durations stay in milliseconds (``120ms``), longer ones in s."""
    if ms < 1000:
        return f"{ms:.0f}ms"
    return f"{ms / 1000:.2f}s"


def _paint(text: str, code: str, enabled: bool) -> str:
    return f"{code}{text}{_RESET}" if enabled else text


def _fit(text: str, width: int) -> str:
    return text if len(text) <= width else text[: max(1, width - 3)] + "..."


def _use_unicode_marks(stream: TextIO) -> bool:
    encoding = getattr(stream, "encoding", "") or ""
    return "utf" in encoding.lower()


def print_table(
    results: list[CheckResult],
    *,
    stream: TextIO | None = None,
    color: bool | None = None,
) -> None:
    """Print the results table plus the ``X/Y checks passed`` summary line.

    ``color=True/False`` forces ANSI escapes on/off (``--no-color`` passes
    False); ``color=None`` autodetects from the stream and ``NO_COLOR``.
    """
    out = stream if stream is not None else sys.stdout
    use_color = colors_enabled(out) if color is None else color
    if not results:
        print("no checks configured", file=out)
        return

    pass_mark, fail_mark = (
        (_PASS_MARK, _FAIL_MARK) if _use_unicode_marks(out) else (_PASS_ASCII, _FAIL_ASCII)
    )

    # Widths come from the longest cell per column; TARGET and DETAILS are
    # capped so one runaway URL or error string cannot destroy the layout.
    type_w = max(len(_HEADERS[1]), max(len(r.name) for r in results))
    target_w = max(len(_HEADERS[2]), min(_MAX_TARGET_WIDTH, max(len(r.target) for r in results)))
    details_w = max(len(_HEADERS[3]), min(_MAX_DETAILS_WIDTH, max(len(r.details) for r in results)))
    time_w = max(len(_HEADERS[4]), max(len(format_duration(r.duration_ms)) for r in results))
    error_w = max(len(_HEADERS[5]), max(len(r.error) if r.error else 0 for r in results))
    status_w = len(_HEADERS[0])
    widths = (status_w, type_w, target_w, details_w, time_w, error_w)

    def _cell(text: str, width: int, code: str | None = None) -> str:
        # Pad first, paint second: escape sequences must not count toward
        # the column width or the table slowly loses alignment.
        padded = _fit(text, width).ljust(width)
        return _paint(padded, code, use_color) if code else padded

    def _row(*cells: str) -> str:
        return "  ".join(cells).rstrip()

    print(_row(*[_cell(_HEADERS[i], widths[i]) for i in range(6)]), file=out)
    for result in results:
        mark = pass_mark if result.ok else fail_mark
        code = _GREEN if result.ok else _RED
        print(
            _row(
                _cell(mark, status_w, code),
                _cell(result.name, type_w),
                _cell(result.target, target_w),
                _cell(result.details, details_w),
                _cell(format_duration(result.duration_ms), time_w, _DIM),
                _cell(result.error or "", error_w, _RED if result.error else None),
            ),
            file=out,
        )

    failed = sum(1 for result in results if not result.ok)
    summary = f"{len(results) - failed}/{len(results)} checks passed"
    print(_paint(summary, _GREEN if failed == 0 else _RED, use_color), file=out)
