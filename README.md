# logfold

**Log template parsing + lossless compression**, built on the
[Drain](https://doi.org/10.1109/ICWS.2017.13) algorithm
(He et al., *"Drain: An Online Log Parsing Approach with Fixed Depth Tree"*,
ICWS 2017).

Repetitive application logs are mostly the same few sentences repeated with
different variable parts (ids, IPs, timestamps, UUIDs). Drain discovers those
sentence *templates*; logfold then stores a log as a small template dictionary
plus, per line, just the template id and the variable substrings. That removes
the redundancy structurally before a general-purpose compressor ever runs — and
the transform is **exactly reversible**.

```
"User 17 logged in from 10.0.0.4"     ┐
"User 88 logged in from 10.0.0.9"     ├─►  template:  User <*> logged in from <*>
"User 4  logged in from 10.0.0.2"     ┘    records:   (0, ["17","10.0.0.4"]) ...
```

## Why it works

- **Drain parser** — a fixed-depth parse tree keyed by token count and leading
  tokens. Within a leaf group, a new line joins an existing template if
  token-level similarity meets the threshold; differing positions become the
  `<*>` wildcard. Tokenization is on single spaces.
- **Lossless codec** — the archive stores the template list and, per original
  line, `(template_id, [variable substrings])`. Reconstruction fills the
  wildcard slots back in order. `decompress(compress(lines)) == lines` exactly.

> **Losslessness note.** A template's wildcard positions can grow as more lines
> are parsed, so logfold parses the whole file first to finalize templates, then
> re-derives each line's variables against the *final* template. The on-disk
> `.lf` format is the serialized archive run through stdlib gzip.

## Install

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -e ".[dev]"
```

## CLI

```bash
logfold parse app.log                 # line count, template count, top templates
logfold compress app.log -o app.lf    # lossless archive
logfold decompress app.lf -o out.log  # exact original back
logfold ratio app.log                 # original vs logfold vs gzip (all measured)
```

### Example

```
$ logfold parse app.log
lines      : 5000
templates  : 4

top 5 templates by line count:
  [  2000]  User <*> logged in from <*>
  [  1500]  GET <*> 200 <*>ms
  ...

$ logfold ratio app.log
original :     220000 bytes
logfold  :      ...   bytes  (NNx smaller)
gzip     :      ...   bytes  (NNx smaller)
```

## When it shines / caveats

- **Shines** on highly repetitive, space-separated, structured logs — the more
  the same templates repeat, the bigger the win.
- **Honest caveats:**
  - On low-redundancy or free-form text, gzip alone can match or beat logfold;
    logfold's advantage is *structural*, not entropy coding.
  - Tokenization is on single spaces. Exact round-trip is guaranteed for
    `\n`-terminated UTF-8 text logs; `\r` and other characters are preserved as
    part of token content. Tab-aligned columns are treated as one token.
  - Drain is a heuristic parser. Template *quality* depends on `--max-depth` and
    `--sim-threshold`; losslessness does **not** — variables are always stored
    verbatim regardless of how templates are grouped.

## Development

```bash
pytest        # runs unit tests with coverage (configured in pyproject.toml)
```

## License

Apache-2.0 — Copyright 2026 Sunny.
