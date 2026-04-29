"""Shared helpers for AI-call chunking and per-section markdown formatting.

Used by tools that drive AI calls per document section (summarizer,
quiz_generator) to decide whether to chunk, to do the chunking, and to
format the AI's response into a heading-leveled markdown block.
"""

from typing import Any, Dict, List

from libs.ai_client import estimate_tokens, split_content, get_effective_limit
from libs.markdown_formatter import format_section_title, shift_headings

# Tokens reserved as a buffer when computing per-chunk size — keeps each
# AI call comfortably under the model's effective input limit even after
# the prompt + a chunk + small overhead.
CHUNKING_BUFFER_TOKENS = 100

# Hard floor on per-chunk size so transient rate-limit dips can't produce
# zero/negative max_tokens that crash split_content (audit M3).
MIN_CHUNK_TOKENS = 256


def format_ai_response(text: str, title: str, level: int) -> str:
    """Wrap an AI-generated markdown blob with a section heading + emoji.

    Shifts the AI's headings deeper by ``level + 1`` so its top-level ``#``
    becomes the correct depth in the final document.
    """
    shifted = shift_headings(text, level + 1)
    section_title = format_section_title(title, level)
    return f"{section_title}\n\n{shifted}"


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
