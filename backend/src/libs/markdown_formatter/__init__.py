"""Markdown formatting utilities for AI responses."""

import re

HEADING_PATTERN = re.compile(r"^(#{1,6})\s", re.MULTILINE)

LEVEL_EMOJIS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣"]


def format_section_title(title: str, level: int) -> str:
    """Format a section title with correct heading level and emoji.

    Level 1 → ## 1️⃣ Title
    Level 2 → ### 2️⃣ Title
    Level 3 → #### 3️⃣ Title
    """
    hashes = "#" * (level + 1)
    emoji = LEVEL_EMOJIS[level - 1] if 1 <= level <= len(LEVEL_EMOJIS) else ""
    return f"{hashes} {emoji} {title}"


def shift_headings(markdown: str, offset: int) -> str:
    """Shift all markdown headings by ``offset`` levels.

    The offset can be negative — useful when the AI overshot and emitted
    `##` (or deeper) as its intended top-level. We clamp to the valid
    `[1, 6]` range so we never produce zero-hash "headings" (which would
    silently corrupt the markdown) or `#######` (which renders as plain
    text).
    """
    def replace_heading(match: re.Match) -> str:
        current_hashes = match.group(1)
        new_level = max(1, min(len(current_hashes) + offset, 6))
        return "#" * new_level + " "

    return HEADING_PATTERN.sub(replace_heading, markdown)


__all__ = ["format_section_title", "shift_headings"]
