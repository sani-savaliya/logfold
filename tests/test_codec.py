"""Round-trip losslessness tests — the project's primary gate."""

from __future__ import annotations

import pytest

from logfold.codec import (
    Archive,
    compress,
    decompress,
    deserialize,
    reconstruct,
    serialize,
)
from logfold.drain import WILDCARD


def roundtrip(lines: list[str]) -> list[str]:
    return decompress(compress(lines))


def test_roundtrip_uniform_repetitive():
    lines = [f"User {i} logged in from 10.0.0.{i % 7}" for i in range(200)]
    assert roundtrip(lines) == lines


def test_roundtrip_mixed_shapes():
    lines = [
        "User 1 logged in from 10.0.0.1",
        "GET /api/users 200 12ms",
        "ERROR something broke at line 42",
        "User 99 logged in from 10.0.0.9",
        "GET /api/orders 500 800ms",
    ]
    assert roundtrip(lines) == lines


def test_roundtrip_empty_file():
    assert roundtrip([]) == []


def test_roundtrip_single_line():
    assert roundtrip(["just one line here"]) == ["just one line here"]


def test_roundtrip_empty_and_blank_lines():
    lines = ["", "", "a b c", "", "a b d"]
    assert roundtrip(lines) == lines


def test_roundtrip_uuids_ips_numbers():
    lines = [
        "req 550e8400-e29b-41d4-a716-446655440000 from 192.168.1.5 took 12ms",
        "req 6ba7b810-9dad-11d1-80b4-00c04fd430c8 from 192.168.1.9 took 7ms",
        "req 6ba7b811-9dad-11d1-80b4-00c04fd430c8 from 10.0.0.1 took 99ms",
    ]
    assert roundtrip(lines) == lines


def test_roundtrip_multiple_consecutive_spaces():
    # Multiple spaces produce empty tokens; round-trip must still be exact.
    lines = ["a  b   c", "a  b   d"]
    assert roundtrip(lines) == lines


def test_roundtrip_special_characters():
    lines = [
        'json {"k": "v1", "n": 1}',
        'json {"k": "v2", "n": 2}',
        "unicode héllo wörld 1",
        "unicode héllo wörld 2",
    ]
    assert roundtrip(lines) == lines


def test_roundtrip_single_token_lines():
    lines = ["alpha", "beta", "gamma", "alpha"]
    assert roundtrip(lines) == lines


def test_serialize_deserialize_roundtrip():
    lines = [f"User {i} logged in" for i in range(30)]
    archive = compress(lines)
    blob = serialize(archive)
    restored = deserialize(blob)
    assert decompress(restored) == lines
    assert restored.template_count() == archive.template_count()


def test_trailing_newline_flag_carried():
    lines = ["a b c", "a b d"]
    archive = compress(lines, trailing_newline=False)
    blob = serialize(archive)
    assert deserialize(blob).trailing_newline is False


def test_reconstruct_helper():
    assert reconstruct(["User", WILDCARD, "in"], ["7"]) == "User 7 in"


def test_reconstruct_too_many_variables_raises():
    with pytest.raises(ValueError):
        reconstruct(["a", WILDCARD], ["x", "y"])


def test_decompress_bad_template_id_raises():
    bad = Archive(templates=[["a", "b"]], records=[(5, [])])
    with pytest.raises(ValueError):
        decompress(bad)


def test_deserialize_rejects_garbage():
    with pytest.raises(ValueError):
        deserialize(b"not json at all")
    with pytest.raises(ValueError):
        deserialize(b'{"magic":"nope"}')


def test_deserialize_rejects_bad_version():
    blob = serialize(compress(["a b"]))
    tampered = blob.replace(b'"version":1', b'"version":99')
    with pytest.raises(ValueError):
        deserialize(tampered)
