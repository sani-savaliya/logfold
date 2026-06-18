"""Compression-ratio measurement helpers (honest, all measured)."""

from __future__ import annotations

import gzip
from dataclasses import dataclass

from logfold.codec import compress, serialize


@dataclass(frozen=True)
class RatioReport:
    """Measured sizes in bytes and derived ratios."""

    original_bytes: int
    logfold_bytes: int
    gzip_bytes: int

    @property
    def logfold_ratio(self) -> float:
        return self._ratio(self.logfold_bytes)

    @property
    def gzip_ratio(self) -> float:
        return self._ratio(self.gzip_bytes)

    def _ratio(self, size: int) -> float:
        if size == 0:
            return 0.0
        return self.original_bytes / size


def measure(
    text: str,
    lines: list[str],
    trailing_newline: bool = True,
) -> RatioReport:
    """Measure original, logfold, and gzip sizes for the given log.

    ``text`` is the exact original file content (used for original + gzip
    sizes). ``lines`` is the parsed line list fed to the codec.
    """
    original = text.encode("utf-8")
    archive = compress(lines, trailing_newline=trailing_newline)
    # logfold_bytes is the real on-disk .lf artifact: the serialized archive
    # (templates deduplicated) run through stdlib gzip — exactly what the
    # `compress` command writes. We compare it against plain gzip of the
    # original so the structural template-dedup win is measured honestly.
    logfold_bytes = len(gzip.compress(serialize(archive), compresslevel=9))
    gzip_bytes = len(gzip.compress(original, compresslevel=9))
    return RatioReport(
        original_bytes=len(original),
        logfold_bytes=logfold_bytes,
        gzip_bytes=gzip_bytes,
    )
