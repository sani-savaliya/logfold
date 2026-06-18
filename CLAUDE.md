# logfold — project notes for Claude

## What this is
A small Python dev-tool: parse logs into templates (Drain algorithm) and
losslessly compress repetitive logs as `(template_id, variables)`.

Paper: He et al., "Drain: An Online Log Parsing Approach with Fixed Depth Tree",
ICWS 2017. Only cite measured claims — never fabricate ratios.

## Layout (src layout)
- `src/logfold/drain.py`  — Drain parser (fixed-depth tree, similarity merge).
- `src/logfold/codec.py`  — lossless archive: two-pass compress + reconstruct.
- `src/logfold/logio.py`  — file <-> lines with trailing-newline fidelity.
- `src/logfold/ratio.py`  — measured original/logfold/gzip sizes.
- `src/logfold/cli.py`    — Typer CLI: parse / compress / decompress / ratio.
- `tests/`                — pytest; round-trip is the gate.

## Invariants (do not break)
1. **`decompress(compress(lines)) == lines` exactly.** This is the #1 rule.
   Variables are stored verbatim; template grouping never affects fidelity.
2. Templates can grow wildcards over time → compress() finalizes templates in
   pass 1, then re-derives variables in pass 2. Keep that ordering.
3. Tokenize on single spaces only, reconstruct with `" ".join`.

## Build & test
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
pytest
```

## Style
Small typed files (<400 lines), explicit errors, immutable-ish dataclasses.
Light deps only: typer, pytest, pytest-cov. No network, no ML libs.
