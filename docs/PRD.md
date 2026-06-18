# logfold — Product Requirements (v0.1.0)

## Problem
Application and infrastructure logs are highly repetitive: a handful of message
"templates" repeat millions of times with only the variable parts changing. Raw
storage and even general-purpose compressors leave structural redundancy on the
table, and the structure is invisible for downstream analysis.

## Goal
A small, honest CLI that (1) discovers log templates and (2) compresses a log
file **losslessly** by separating template structure from variable values, then
reports measured size savings against gzip.

## Background — Drain
He et al., *"Drain: An Online Log Parsing Approach with Fixed Depth Tree"*,
ICWS 2017. Drain parses each line online using a fixed-depth parse tree keyed by
token count and leading tokens, then matches lines to templates by token-level
similarity, generalizing differing positions to a `<*>` wildcard.

## Functional requirements

| # | Requirement |
|---|-------------|
| F1 | Parse logs into Drain templates; tokenize on single spaces. |
| F2 | Lossless compress: store templates + per-line `(template_id, variables)`. |
| F3 | `decompress(compress(lines)) == lines` exactly. **(gate)** |
| F4 | CLI `parse`: line count, template count, top templates with counts. |
| F5 | CLI `compress -o` / `decompress -o`. |
| F6 | CLI `ratio`: original, logfold, gzip bytes + ratios (all measured). |
| F7 | Handle edge cases: empty file, single line, numbers/IPs/UUIDs. |

## Non-functional
- Python 3.10+; light deps (typer, pytest, pytest-cov); no network/ML.
- Small typed files; explicit errors; 80%+ test coverage.
- Honesty: only measured claims; accurate paper citation.

## Design decisions
- **Two-pass compression.** Template wildcards can grow as parsing proceeds, so
  templates are finalized in a first pass and per-line variables re-derived in a
  second pass against the final templates. Guarantees F3.
- **On-disk `.lf`.** Serialized JSON archive (template dedup) piped through
  stdlib gzip. The `ratio` command compares the *raw* serialized archive vs gzip
  of the original to make the structural win visible.
- **Trailing-newline flag** stored in the archive for byte-exact file output.

## Out of scope (v0.1.0)
- Streaming/online incremental archives, regex preprocessing of variables,
  multi-file corpora, non-space tokenization, parallelism.

## Success criteria
- Drain extracts the expected single template from synthetic uniform logs.
- Round-trip exact on synthetic + edge inputs.
- logfold beats gzip on highly repetitive logs (measured in tests).
