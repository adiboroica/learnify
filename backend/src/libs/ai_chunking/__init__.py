"""Shared helpers for AI-call chunking and per-section markdown formatting.

Used by tools that drive AI calls per document section (summarizer,
quiz_generator) to decide whether to chunk, to do the chunking, and to
format the AI's response into a heading-leveled markdown block.
"""

from typing import Any, Dict, List

import re

from libs.ai_client import estimate_tokens, split_content, get_effective_limit
from libs.markdown_formatter import format_section_title, shift_headings

# Mirrors `markdown_formatter.HEADING_PATTERN` — duplicated as a private
# helper here because we only need to *find* depths, not transform them.
_HEADING_DEPTH_RE = re.compile(r"^(#{1,6})\s", re.MULTILINE)

# Tokens reserved as a buffer when computing per-chunk size — keeps each
# AI call comfortably under the model's effective input limit even after
# the prompt + a chunk + small overhead.
CHUNKING_BUFFER_TOKENS = 100

# Hard floor on per-chunk size so transient rate-limit dips can't produce
# zero/negative max_tokens that crash split_content (audit M3).
MIN_CHUNK_TOKENS = 256


def format_ai_response(text: str, title: str, level: int) -> str:
    """Wrap an AI-generated markdown blob with a section heading + emoji.

    First strips a redundant top-of-document wrapper heading if present
    (the AI tends to add a single umbrella label like "Summary of the
    Text" before its actual content; left in place it produces a section
    title with exactly one orphan child heading).

    Then auto-normalises the AI's heading depth: whatever the AI used as
    *its* top-level after the strip, it is shifted to land at
    ``level + 2`` — exactly one deeper than the section title at
    ``level + 1``. This keeps the rendered outline contiguous instead of
    skipping a level when the AI ignores the prompt's "use a single
    ``#``" instruction.
    """
    text = _strip_redundant_wrapper(text)
    target_top_depth = level + 2
    matches = _HEADING_DEPTH_RE.findall(text)
    if matches:
        ai_min_depth = min(len(m) for m in matches)
        offset = target_top_depth - ai_min_depth
        text = shift_headings(text, offset)
    section_title = format_section_title(title, level)
    return f"{section_title}\n\n{text}"


def _strip_redundant_wrapper(text: str) -> str:
    """Remove a single top-of-document wrapper heading.

    The AI tends to label its output with one umbrella heading
    (e.g. "Summary of the Text") that wraps ALL its real content. That
    leaves us with a section title containing exactly one child heading,
    which is structurally meaningless and reads as a bug. Strip it when
    it's the first heading AND the only heading at its depth — those two
    conditions together identify the wrapper without false positives on
    legitimate single-heading outputs.
    """
    matches = list(_HEADING_DEPTH_RE.finditer(text))
    if not matches:
        return text
    first = matches[0]
    first_depth = len(first.group(1))
    same_depth_count = sum(1 for m in matches if len(m.group(1)) == first_depth)
    if same_depth_count > 1:
        return text  # multiple top-level siblings → not a wrapper
    line_end = text.find("\n", first.end())
    if line_end == -1:
        return text[: first.start()].rstrip()
    cut_to = line_end + 1
    if cut_to < len(text) and text[cut_to] == "\n":
        cut_to += 1
    return (text[: first.start()] + text[cut_to:]).lstrip("\n")


def needs_chunking(model: str, prompt: str, content: List[Dict[str, Any]]) -> bool:
    """True if (prompt + content) exceeds the model's effective input limit."""
    prompt_tokens = estimate_tokens(prompt, model)
    content_tokens = estimate_tokens(content, model)
    effective = get_effective_limit(model)
    return content_tokens + prompt_tokens > effective


def chunk_content(
    model: str, prompt: str, content: List[Dict[str, Any]]
) -> List[List[Dict[str, Any]]]:
    """Split content into chunks that fit within the effective limit (minus buffer).

    Clamps the per-chunk size to ``MIN_CHUNK_TOKENS`` so a near-exhausted
    rate-limit budget can't drive ``max_content_tokens`` to ≤0 (which would
    break ``range(0, n, step)`` downstream).
    """
    prompt_tokens = estimate_tokens(prompt, model)
    effective = get_effective_limit(model)
    max_content_tokens = max(
        effective - prompt_tokens - CHUNKING_BUFFER_TOKENS, MIN_CHUNK_TOKENS
    )
    return split_content(content, max_content_tokens, model)


__all__ = [
    "CHUNKING_BUFFER_TOKENS",
    "format_ai_response",
    "needs_chunking",
    "chunk_content",
]
