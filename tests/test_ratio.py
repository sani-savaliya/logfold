"""Compression-ratio tests — logfold beats gzip on repetitive logs."""

from __future__ import annotations

import gzip

from logfold.codec import compress, decompress, serialize
from logfold.ratio import measure


def _make_repetitive(n: int = 3000) -> tuple[str, list[str]]:
    lines = [
        f"User {i} logged in from 10.0.0.{i % 254 + 1} session abc{i}"
        for i in range(n)
    ]
    text = "\n".join(lines) + "\n"
    return text, lines


def test_ratio_lossless_then_beats_gzip():
    text, lines = _make_repetitive()
    # 1) still lossless
    assert decompress(compress(lines)) == lines
    # 2) raw serialized archive is smaller than gzip of the original
    report = measure(text, lines)
    assert report.original_bytes > 0
    assert report.logfold_bytes < report.gzip_bytes
    assert report.logfold_ratio > report.gzip_ratio


def test_lf_format_smaller_than_gzip_of_original():
    # The on-disk .lf is gzip(serialize(archive)); it should beat plain gzip
    # on highly repetitive input because templates are deduplicated first.
    text, lines = _make_repetitive()
    archive = compress(lines)
    lf_bytes = len(gzip.compress(serialize(archive), compresslevel=9))
    plain_gzip = len(gzip.compress(text.encode("utf-8"), compresslevel=9))
    assert lf_bytes < plain_gzip


def test_ratio_zero_division_safe():
    report = measure("", [], trailing_newline=False)
    assert report.original_bytes == 0
    assert report.logfold_ratio == 0.0
