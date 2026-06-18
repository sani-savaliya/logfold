"""CLI tests via Typer's CliRunner."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from logfold.cli import app

runner = CliRunner()

SAMPLE = "\n".join(
    [f"User {i} logged in from 10.0.0.{i % 5}" for i in range(40)]
    + [f"GET /api/item/{i} 200 {i}ms" for i in range(40)]
) + "\n"


def _write(tmp_path: Path, name: str, content: str) -> Path:
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return p


def test_version():
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout.strip()


def test_parse_command(tmp_path: Path):
    log = _write(tmp_path, "app.log", SAMPLE)
    result = runner.invoke(app, ["parse", str(log)])
    assert result.exit_code == 0
    assert "lines      : 80" in result.stdout
    assert "templates  : 2" in result.stdout
    assert "logged in from" in result.stdout


def test_parse_missing_file():
    result = runner.invoke(app, ["parse", "does_not_exist.log"])
    assert result.exit_code == 2


def test_compress_decompress_roundtrip_cli(tmp_path: Path):
    log = _write(tmp_path, "app.log", SAMPLE)
    archive = tmp_path / "app.lf"
    out = tmp_path / "out.log"

    r1 = runner.invoke(app, ["compress", str(log), "-o", str(archive)])
    assert r1.exit_code == 0
    assert archive.exists()

    r2 = runner.invoke(app, ["decompress", str(archive), "-o", str(out)])
    assert r2.exit_code == 0

    assert out.read_bytes() == log.read_bytes()


def test_decompress_missing_file(tmp_path: Path):
    out = tmp_path / "out.log"
    result = runner.invoke(app, ["decompress", "nope.lf", "-o", str(out)])
    assert result.exit_code == 2


def test_ratio_command(tmp_path: Path):
    log = _write(tmp_path, "app.log", SAMPLE)
    result = runner.invoke(app, ["ratio", str(log)])
    assert result.exit_code == 0
    assert "original :" in result.stdout
    assert "logfold  :" in result.stdout
    assert "gzip     :" in result.stdout


def test_roundtrip_file_without_trailing_newline(tmp_path: Path):
    content = "a b c\na b d"  # no trailing newline
    log = _write(tmp_path, "n.log", content)
    archive = tmp_path / "n.lf"
    out = tmp_path / "n_out.log"
    runner.invoke(app, ["compress", str(log), "-o", str(archive)])
    runner.invoke(app, ["decompress", str(archive), "-o", str(out)])
    assert out.read_bytes() == log.read_bytes()
