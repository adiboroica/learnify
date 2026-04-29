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
    """Shift all markdown headings by offset levels. Caps at h6.

    The AI is instructed to use # as its top-level heading.
    We shift by (section_level + 1) so # becomes the right depth
    in the final document.
    """
    def replace_heading(match: re.Match) -> str:
        current_hashes = match.group(1)
        new_level = min(len(current_hashes) + offset, 6)
        return "#" * new_level + " "

    return HEADING_PATTERN.sub(replace_heading, markdown)


__all__ = ["format_section_title", "shift_headings"]
