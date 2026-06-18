"""Drain log parser — fixed-depth parse tree (He et al., ICWS 2017).

This is a faithful but compact implementation of the Drain algorithm:

  1. Lines are tokenized on whitespace.
  2. The first-level tree node is keyed by token count.
  3. The next levels are keyed by the leading tokens (up to ``max_depth``),
     which gives the "fixed depth" property.
  4. Inside a leaf group, an incoming line is matched against existing
     templates by token-level similarity. If the best match meets
     ``sim_threshold`` the template is updated (differing token positions
     become the ``<*>`` wildcard); otherwise a new template is created.

The parser is deterministic: feeding the same lines in the same order
always yields the same templates and assignments. This determinism is what
the codec relies on for lossless round-trips.
"""

from __future__ import annotations

from dataclasses import dataclass, field

WILDCARD = "<*>"

# Tokens that contain a digit are treated as likely variables on the very
# first observation, which helps Drain converge faster on numeric fields.
# This is a heuristic from the paper's reference implementation; it never
# affects losslessness because actual variable values are stored separately.


def _has_digit(token: str) -> bool:
    return any(ch.isdigit() for ch in token)


def tokenize(line: str) -> list[str]:
    """Split a log line into tokens on single spaces.

    We split on the single space character (not arbitrary whitespace) so that
    ``" ".join(tokens)`` reconstructs the original line exactly. See the codec
    module for how exact reconstruction is guaranteed for any line.
    """
    return line.split(" ")


@dataclass
class Template:
    """A discovered log template.

    ``tokens`` is the token sequence with variable positions set to
    :data:`WILDCARD`. ``count`` is how many lines matched this template.
    """

    template_id: int
    tokens: list[str]
    count: int = 0

    @property
    def text(self) -> str:
        return " ".join(self.tokens)

    def wildcard_positions(self) -> list[int]:
        return [i for i, t in enumerate(self.tokens) if t == WILDCARD]


@dataclass
class _Node:
    """Internal parse-tree node."""

    children: dict[str, "_Node"] = field(default_factory=dict)
    groups: list[Template] = field(default_factory=list)


def _similarity(template_tokens: list[str], line_tokens: list[str]) -> float:
    """Fraction of positions where tokens agree (wildcards count as agree).

    Both sequences are guaranteed to have the same length by the caller
    (they live in the same token-count bucket).
    """
    if not template_tokens:
        return 1.0
    same = 0
    for t_tok, l_tok in zip(template_tokens, line_tokens):
        if t_tok == WILDCARD or t_tok == l_tok:
            same += 1
    return same / len(template_tokens)


class Drain:
    """Online Drain parser with a fixed-depth parse tree.

    Args:
        max_depth: Maximum tree depth (number of leading-token levels).
            Must be >= 2. The paper recommends small values (3-5).
        sim_threshold: Minimum token similarity (0..1) to join an existing
            template instead of creating a new one.
        max_children: Cap on distinct leading-token branches per node; extra
            branches collapse under a wildcard branch to bound tree width.
    """

    def __init__(
        self,
        max_depth: int = 4,
        sim_threshold: float = 0.5,
        max_children: int = 100,
    ) -> None:
        if max_depth < 2:
            raise ValueError("max_depth must be >= 2")
        if not 0.0 <= sim_threshold <= 1.0:
            raise ValueError("sim_threshold must be in [0, 1]")
        if max_children < 1:
            raise ValueError("max_children must be >= 1")
        self.max_depth = max_depth
        self.sim_threshold = sim_threshold
        self.max_children = max_children
        self._root = _Node()
        self._templates: list[Template] = []

    @property
    def templates(self) -> list[Template]:
        """All discovered templates, ordered by id (= discovery order)."""
        return list(self._templates)

    def _leaf_for(self, tokens: list[str], create: bool) -> _Node | None:
        """Walk the tree to the leaf group node for ``tokens``.

        Returns ``None`` when ``create`` is False and the path is absent.
        """
        node = self._root
        # Level 1: token count.
        count_key = str(len(tokens))
        node = self._descend(node, count_key, create)
        if node is None:
            return None

        # Levels 2..max_depth: leading tokens. Tokens that contain a digit
        # are routed under the wildcard branch so numeric leading fields do
        # not explode the tree.
        depth = 1
        for token in tokens:
            if depth >= self.max_depth:
                break
            key = WILDCARD if _has_digit(token) else token
            node = self._descend(node, key, create)
            if node is None:
                return None
            depth += 1
        return node

    def _descend(self, node: _Node, key: str, create: bool) -> _Node | None:
        child = node.children.get(key)
        if child is not None:
            return child
        if not create:
            # Fall back to an existing wildcard branch if present.
            return node.children.get(WILDCARD)
        if len(node.children) >= self.max_children:
            wild = node.children.get(WILDCARD)
            if wild is None:
                wild = _Node()
                node.children[WILDCARD] = wild
            return wild
        new_node = _Node()
        node.children[key] = new_node
        return new_node

    def add(self, line: str) -> tuple[int, list[str]]:
        """Add one log line, returning ``(template_id, variable_values)``.

        ``variable_values`` are the substrings filling the ``<*>`` slots, in
        left-to-right order, so the original line can be reconstructed.
        """
        tokens = tokenize(line)
        leaf = self._leaf_for(tokens, create=True)
        assert leaf is not None  # create=True never returns None

        best: Template | None = None
        best_sim = -1.0
        for tmpl in leaf.groups:
            if len(tmpl.tokens) != len(tokens):
                continue
            sim = _similarity(tmpl.tokens, tokens)
            if sim > best_sim:
                best_sim = sim
                best = tmpl

        if best is not None and best_sim >= self.sim_threshold:
            self._update_template(best, tokens)
            template = best
        else:
            template = Template(
                template_id=len(self._templates),
                tokens=list(tokens),
            )
            self._templates.append(template)
            leaf.groups.append(template)

        template.count += 1
        variables = [
            tokens[i] for i in range(len(tokens)) if template.tokens[i] == WILDCARD
        ]
        return template.template_id, variables

    @staticmethod
    def _update_template(template: Template, tokens: list[str]) -> None:
        """Mark positions that differ as wildcards (immutable-style rebuild)."""
        new_tokens = [
            t_tok if (t_tok == WILDCARD or t_tok == l_tok) else WILDCARD
            for t_tok, l_tok in zip(template.tokens, tokens)
        ]
        template.tokens = new_tokens

    def parse(self, lines: list[str]) -> list[tuple[int, list[str]]]:
        """Parse many lines, returning per-line ``(template_id, variables)``."""
        return [self.add(line) for line in lines]
