"""logfold command-line interface (Typer)."""

from __future__ import annotations

import gzip
from pathlib import Path

import typer

from logfold import __version__
from logfold.codec import compress, decompress, deserialize, serialize
from logfold.logio import had_trailing_newline, join_lines, split_text
from logfold.ratio import measure

app = typer.Typer(
    add_completion=False,
    help="logfold — log template parsing + lossless compression (Drain).",
)


def _read(path: Path) -> tuple[str, list[str], bool]:
    if not path.exists():
        typer.secho(f"error: file not found: {path}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=2)
    # Read bytes and decode ourselves so newlines are never translated; this
    # keeps round-trips byte-exact regardless of platform line endings.
    text = path.read_bytes().decode("utf-8")
    return text, split_text(text), had_trailing_newline(text)


@app.command()
def parse(
    logfile: Path = typer.Argument(..., help="Path to a log file."),
    top: int = typer.Option(5, "--top", "-n", help="How many top templates to show."),
    max_depth: int = typer.Option(4, help="Drain parse-tree depth."),
    sim_threshold: float = typer.Option(0.5, help="Drain similarity threshold."),
) -> None:
    """Parse a log into templates and print a summary."""
    _text, lines, _trailing = _read(logfile)
    archive = compress(lines, max_depth=max_depth, sim_threshold=sim_threshold)
    counts: dict[int, int] = {}
    for tid, _vars in archive.records:
        counts[tid] = counts.get(tid, 0) + 1

    typer.echo(f"lines      : {archive.line_count()}")
    typer.echo(f"templates  : {archive.template_count()}")
    typer.echo("")
    typer.echo(f"top {top} templates by line count:")
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:top]
    for tid, n in ranked:
        text = " ".join(archive.templates[tid])
        typer.echo(f"  [{n:>6}]  {text}")


@app.command(name="compress")
def compress_cmd(
    logfile: Path = typer.Argument(..., help="Path to a log file."),
    out: Path = typer.Option(..., "--out", "-o", help="Output .lf archive path."),
    max_depth: int = typer.Option(4, help="Drain parse-tree depth."),
    sim_threshold: float = typer.Option(0.5, help="Drain similarity threshold."),
) -> None:
    """Losslessly compress a log file into a .lf archive."""
    _text, lines, trailing = _read(logfile)
    archive = compress(
        lines,
        max_depth=max_depth,
        sim_threshold=sim_threshold,
        trailing_newline=trailing,
    )
    blob = gzip.compress(serialize(archive), compresslevel=9)
    out.write_bytes(blob)
    typer.echo(f"wrote {out} ({len(blob)} bytes, {archive.template_count()} templates)")


@app.command(name="decompress")
def decompress_cmd(
    archive_path: Path = typer.Argument(..., help="Path to a .lf archive."),
    out: Path = typer.Option(..., "--out", "-o", help="Output log file path."),
) -> None:
    """Decompress a .lf archive back to the exact original log."""
    if not archive_path.exists():
        typer.secho(
            f"error: file not found: {archive_path}", fg=typer.colors.RED, err=True
        )
        raise typer.Exit(code=2)
    blob = gzip.decompress(archive_path.read_bytes())
    archive = deserialize(blob)
    lines = decompress(archive)
    text = join_lines(lines, trailing_newline=archive.trailing_newline)
    # Write bytes directly so the platform never rewrites "\n" -> "\r\n";
    # this keeps decompression byte-exact on Windows.
    out.write_bytes(text.encode("utf-8"))
    typer.echo(f"wrote {out} ({archive.line_count()} lines)")


@app.command()
def ratio(
    logfile: Path = typer.Argument(..., help="Path to a log file."),
) -> None:
    """Report original vs logfold vs gzip sizes (all measured)."""
    text, lines, trailing = _read(logfile)
    report = measure(text, lines, trailing_newline=trailing)
    typer.echo(f"original : {report.original_bytes:>10} bytes")
    typer.echo(
        f"logfold  : {report.logfold_bytes:>10} bytes  "
        f"({report.logfold_ratio:.2f}x smaller)"
    )
    typer.echo(
        f"gzip     : {report.gzip_bytes:>10} bytes  "
        f"({report.gzip_ratio:.2f}x smaller)"
    )


@app.command()
def version() -> None:
    """Print the logfold version."""
    typer.echo(__version__)


def main() -> None:  # pragma: no cover - thin entrypoint
    app()


if __name__ == "__main__":  # pragma: no cover
    main()
