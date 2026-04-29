"""Build a forest of nested sections from a flat, document-order list.

Each item must expose a `level` attribute (an int) and a `children` attribute
(a list). The function walks the flat list and attaches each item to the most
recent ancestor whose level is strictly smaller. Items with the same or
smaller level start a new sibling/root.

Example input (flat, document order):
    level=1 "Book"
    level=2 "Chapter 1"
    level=2 "Chapter 2"
    level=3 "Section 2.1"

Result (forest of one tree):
    "Book"
    └── "Chapter 1"
    └── "Chapter 2"
        └── "Section 2.1"
"""

from typing import List, TypeVar

T = TypeVar("T")


def build_tree(
    items: List[T],
    level_attr: str = "level",
    children_attr: str = "children",
) -> List[T]:
    """Group flat items into a forest using the level attribute.

    Mutates each item's `children_attr` list in place. Returns the list of
    root items (those with no ancestor in the input).

    Behavior:
    - Empty input → empty forest.
    - Single item → forest of one root.
    - Items with monotonically increasing levels → linear chain of nesting.
    - Items with equal or decreasing levels → sibling/root nodes.
    - Level jumps (e.g., 1 → 3) are tolerated; the deeper item attaches to
      the most recent ancestor with a strictly smaller level.
    """
    roots: List[T] = []
    stack: List[T] = []

    for item in items:
        item_level = getattr(item, level_attr)
        # Pop ancestors until we find one strictly shallower than the item.
        while stack and getattr(stack[-1], level_attr) >= item_level:
            stack.pop()
        if not stack:
            roots.append(item)
        else:
            getattr(stack[-1], children_attr).append(item)
        stack.append(item)

    return roots
