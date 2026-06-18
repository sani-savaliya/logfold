"""Lossless log codec built on the Drain parser.

The codec stores a log file as:

  * a dictionary of templates (token sequences with ``<*>`` slots), and
  * one record per original line: ``(template_id, [variable substrings])``.

Reconstruction fills each template's wildcard slots with the stored variables
in order. Because tokenization splits on a single space and reconstruction
uses ``" ".join``, ``decompress(compress(lines)) == lines`` holds exactly for
any list of strings — including empty lines and lines with arbitrary
punctuation, numbers, IPs, and UUIDs.

Losslessness subtlety
---------------------
A Drain template's wildcard positions can grow as more lines are parsed (a
token that was fixed may later become ``<*>``). To stay lossless we parse the
whole file first so every template is final, then re-derive each line's
variables against the *finalized* template. This is done in :func:`compress`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from logfold.drain import WILDCARD, Drain, tokenize

MAGIC = "logfold"
FORMAT_VERSION = 1


@dataclass(frozen=True)
class Archive:
    """In-memory representation of a logfold archive (immutable)."""

    templates: list[list[str]]  # template_id -> token list with <*> slots
    records: list[tuple[int, list[str]]]  # per line: (template_id, variables)
    trailing_newline: bool = True  # did the source file end with a newline?

    def line_count(self) -> int:
        return len(self.records)

    def template_count(self) -> int:
        return len(self.templates)


def _variables_for(template_tokens: list[str], line_tokens: list[str]) -> list[str]:
    """Extract the substrings of ``line_tokens`` at the template's wildcards.

    Raises ValueError if the line cannot be reconstructed from the template
    (a guard that should never trip given how templates are built).
    """
    if len(template_tokens) != len(line_tokens):
        raise ValueError("token length mismatch between template and line")
    variables: list[str] = []
    for t_tok, l_tok in zip(template_tokens, line_tokens):
        if t_tok == WILDCARD:
            variables.append(l_tok)
        elif t_tok != l_tok:
            raise ValueError("fixed token does not match line; not lossless")
    return variables


def reconstruct(template_tokens: list[str], variables: list[str]) -> str:
    """Fill a template's ``<*>`` slots with ``variables`` and join on space."""
    out: list[str] = []
    var_iter = iter(variables)
    for tok in template_tokens:
        if tok == WILDCARD:
            try:
                out.append(next(var_iter))
            except StopIteration as exc:  # pragma: no cover - guarded by caller
                raise ValueError("too few variables for template") from exc
        else:
            out.append(tok)
    remaining = list(var_iter)
    if remaining:
        raise ValueError("too many variables for template")
    return " ".join(out)


def compress(
    lines: list[str],
    max_depth: int = 4,
    sim_threshold: float = 0.5,
    trailing_newline: bool = True,
) -> Archive:
    """Parse ``lines`` with Drain and build a lossless :class:`Archive`.

    The parser runs once to finalize templates, then a second pass maps each
    original line onto its final template, extracting variable substrings.
    """
    drain = Drain(max_depth=max_depth, sim_threshold=sim_threshold)
    # Pass 1: assign each line a template id; templates keep evolving.
    assignments = [tid for tid, _vars in drain.parse(lines)]
    templates = [t.tokens for t in drain.templates]

    # Pass 2: re-derive variables against the FINAL template tokens.
    records: list[tuple[int, list[str]]] = []
    for line, tid in zip(lines, assignments):
        tmpl = templates[tid]
        variables = _variables_for(tmpl, tokenize(line))
        records.append((tid, variables))

    return Archive(
        templates=templates, records=records, trailing_newline=trailing_newline
    )


def decompress(archive: Archive) -> list[str]:
    """Reconstruct the exact original lines from an :class:`Archive`."""
    lines: list[str] = []
    for tid, variables in archive.records:
        if tid < 0 or tid >= len(archive.templates):
            raise ValueError(f"record references unknown template id {tid}")
        lines.append(reconstruct(archive.templates[tid], variables))
    return lines


def serialize(archive: Archive) -> bytes:
    """Serialize an archive to compact UTF-8 JSON bytes."""
    payload = {
        "magic": MAGIC,
        "version": FORMAT_VERSION,
        "trailing_newline": archive.trailing_newline,
        "templates": archive.templates,
        "records": [[tid, vars_] for tid, vars_ in archive.records],
    }
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return text.encode("utf-8")


def deserialize(data: bytes) -> Archive:
    """Parse archive bytes produced by :func:`serialize`."""
    try:
        payload = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("not a valid logfold archive") from exc
    if not isinstance(payload, dict) or payload.get("magic") != MAGIC:
        raise ValueError("not a valid logfold archive (bad magic)")
    if payload.get("version") != FORMAT_VERSION:
        raise ValueError(f"unsupported logfold version: {payload.get('version')}")
    templates = [list(t) for t in payload["templates"]]
    records = [(int(tid), list(vars_)) for tid, vars_ in payload["records"]]
    trailing = bool(payload.get("trailing_newline", True))
    return Archive(
        templates=templates, records=records, trailing_newline=trailing
    )
