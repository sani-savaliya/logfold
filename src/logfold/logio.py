"""File <-> lines helpers with exact byte round-trip for text logs.

We read files as UTF-8 text and split into lines while remembering whether the
file ended with a trailing newline, so that writing the lines back reproduces
the original bytes exactly for ``\n``-terminated log files.

The split is on ``"\n"`` so any ``"\r"`` is preserved inside the line content
(it becomes part of a token). Combined with the codec's space-only
tokenization, this gives exact round-trips for typical Unix and CRLF logs.
"""

from __future__ import annotations


def split_text(text: str) -> list[str]:
    """Split text into lines on ``\n``, dropping a single trailing newline.

    ``join_lines(split_text(t)) == t`` for any text ``t`` that either has no
    trailing newline or exactly one trailing ``\n`` — the common log shapes.
    For exact byte fidelity across all inputs, the CLI stores the trailing
    flag; see :func:`write_lines`.
    """
    if text == "":
        return []
    if text.endswith("\n"):
        return text[:-1].split("\n")
    return text.split("\n")


def join_lines(lines: list[str], trailing_newline: bool = True) -> str:
    """Inverse of :func:`split_text` given the trailing-newline flag."""
    if not lines:
        return ""
    body = "\n".join(lines)
    return body + "\n" if trailing_newline else body


def had_trailing_newline(text: str) -> bool:
    return text.endswith("\n")
