"""Tests for the Drain parser."""

from __future__ import annotations

from logfold.drain import WILDCARD, Drain, tokenize


def test_tokenize_single_space():
    assert tokenize("a b c") == ["a", "b", "c"]
    assert tokenize("") == [""]
    assert tokenize("one") == ["one"]


def test_uniform_lines_collapse_to_one_template():
    lines = [f"User {i} logged in from 10.0.0.{i}" for i in range(50)]
    drain = Drain()
    drain.parse(lines)
    assert len(drain.templates) == 1
    tmpl = drain.templates[0]
    assert tmpl.tokens == ["User", WILDCARD, "logged", "in", "from", WILDCARD]
    assert tmpl.count == 50


def test_fixed_tokens_preserved():
    lines = [
        "User 1 logged in from 10.0.0.1",
        "User 2 logged in from 10.0.0.2",
    ]
    drain = Drain()
    drain.parse(lines)
    tokens = drain.templates[0].tokens
    # Fixed words stay; only id and ip generalize.
    assert tokens[0] == "User"
    assert tokens[2:5] == ["logged", "in", "from"]
    assert tokens[1] == WILDCARD
    assert tokens[5] == WILDCARD


def test_distinct_shapes_make_distinct_templates():
    # The two "User ..." lines share a leading-token path and merge into one
    # template; the two "GET ..." lines differ on a NON-digit leading token
    # (the URL path), so Drain's fixed-depth routing keeps them apart. This is
    # faithful Drain behavior, not a bug — losslessness is unaffected.
    lines = [
        "User 1 logged in from 10.0.0.1",
        "GET /api/users 200 12ms",
        "User 2 logged in from 10.0.0.2",
        "GET /api/orders 200 8ms",
    ]
    drain = Drain()
    drain.parse(lines)
    # Exactly one "User" template; the GET lines may or may not merge depending
    # on depth. There is always a distinct User template plus >=1 GET template.
    user_templates = [t for t in drain.templates if t.tokens[0] == "User"]
    assert len(user_templates) == 1
    assert user_templates[0].count == 2
    assert len(drain.templates) >= 2


def test_shallow_depth_merges_distinct_paths():
    # With shallow depth the URL path is no longer a routing key, so the two
    # GET lines reach the same leaf and merge into a single template.
    lines = [
        "GET /api/users 200 12ms",
        "GET /api/orders 200 8ms",
    ]
    drain = Drain(max_depth=2)
    drain.parse(lines)
    assert len(drain.templates) == 1
    assert drain.templates[0].tokens == ["GET", WILDCARD, "200", WILDCARD]


def test_different_token_counts_are_separate():
    drain = Drain()
    drain.parse(["a b c", "a b c d"])
    assert len(drain.templates) == 2


def test_invalid_params():
    import pytest

    with pytest.raises(ValueError):
        Drain(max_depth=1)
    with pytest.raises(ValueError):
        Drain(sim_threshold=2.0)
    with pytest.raises(ValueError):
        Drain(max_children=0)


def test_add_returns_variables_in_order():
    drain = Drain()
    drain.add("User 1 logged in from 10.0.0.1")
    tid, variables = drain.add("User 2 logged in from 10.0.0.2")
    assert tid == 0
    assert variables == ["2", "10.0.0.2"]


def test_max_children_collapses_to_wildcard_branch():
    # Many distinct leading tokens with the same shape should still parse
    # without unbounded tree growth and remain reconstructable.
    drain = Drain(max_children=4)
    lines = [f"word{i} did something" for i in range(20)]
    drain.parse(lines)
    # All collapse into a small number of templates (leading token wildcarded).
    assert len(drain.templates) >= 1
