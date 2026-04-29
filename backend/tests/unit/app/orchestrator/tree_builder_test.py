"""Unit tests for the tree_builder helper."""

from dataclasses import dataclass, field
from typing import List

from app.orchestrator.tree_builder import build_tree


@dataclass
class Node:
    """Tiny test fixture mirroring the shape of FileSectionResponse / ResultSection."""

    level: int
    title: str
    children: List["Node"] = field(default_factory=list)


def _make(level: int, title: str) -> Node:
    return Node(level=level, title=title)


class TestBuildTree:
    def test_empty_list_returns_empty_forest(self):
        assert build_tree([]) == []

    def test_single_item_becomes_single_root(self):
        items = [_make(1, "Only")]
        roots = build_tree(items)
        assert len(roots) == 1
        assert roots[0].title == "Only"
        assert roots[0].children == []

    def test_all_same_level_become_siblings(self):
        items = [_make(1, "A"), _make(1, "B"), _make(1, "C")]
        roots = build_tree(items)
        assert [r.title for r in roots] == ["A", "B", "C"]
        assert all(r.children == [] for r in roots)

    def test_simple_parent_with_two_children(self):
        items = [
            _make(1, "Parent"),
            _make(2, "Child1"),
            _make(2, "Child2"),
        ]
        roots = build_tree(items)
        assert len(roots) == 1
        assert roots[0].title == "Parent"
        assert [c.title for c in roots[0].children] == ["Child1", "Child2"]

    def test_three_levels_deep(self):
        items = [
            _make(1, "Book"),
            _make(2, "Chapter"),
            _make(3, "Section"),
        ]
        roots = build_tree(items)
        assert roots[0].title == "Book"
        assert roots[0].children[0].title == "Chapter"
        assert roots[0].children[0].children[0].title == "Section"

    def test_level_jump_attaches_to_most_recent_shallower_ancestor(self):
        # Level jumps from 1 directly to 3 — the level-3 item should attach
        # to the level-1 item (the only shallower ancestor available).
        items = [
            _make(1, "Top"),
            _make(3, "Deep"),
        ]
        roots = build_tree(items)
        assert len(roots) == 1
        assert roots[0].title == "Top"
        assert roots[0].children[0].title == "Deep"

    def test_multiple_roots_with_subtrees(self):
        items = [
            _make(1, "Root1"),
            _make(2, "Child1.1"),
            _make(1, "Root2"),
            _make(2, "Child2.1"),
            _make(2, "Child2.2"),
        ]
        roots = build_tree(items)
        assert [r.title for r in roots] == ["Root1", "Root2"]
        assert [c.title for c in roots[0].children] == ["Child1.1"]
        assert [c.title for c in roots[1].children] == ["Child2.1", "Child2.2"]

    def test_level_zero_anchor(self):
        # max_depth=0 produces a single section at level 0 — should still work.
        items = [_make(0, "Document")]
        roots = build_tree(items)
        assert len(roots) == 1
        assert roots[0].level == 0
        assert roots[0].children == []

    def test_descending_then_ascending(self):
        items = [
            _make(1, "A"),
            _make(2, "A.1"),
            _make(3, "A.1.1"),
            _make(2, "A.2"),         # back up to level 2 — sibling of A.1
            _make(1, "B"),           # back up to level 1 — new root
        ]
        roots = build_tree(items)
        assert [r.title for r in roots] == ["A", "B"]
        assert [c.title for c in roots[0].children] == ["A.1", "A.2"]
        assert [c.title for c in roots[0].children[0].children] == ["A.1.1"]
        assert roots[1].children == []

    def test_does_not_mutate_input_order(self):
        items = [_make(1, "A"), _make(2, "B"), _make(1, "C")]
        original = list(items)
        build_tree(items)
        # The input list reference is preserved in document order; nesting is
        # done via children attributes only.
        assert items == original
