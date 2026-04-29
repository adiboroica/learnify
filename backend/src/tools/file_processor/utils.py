"""Utilities for file extractors."""

import re
from typing import List, Tuple

import pymupdf

from tools.file_processor.models import FileSection, TextBlock, ImageBlock, ContentBlock

# Pre-compiled regex patterns
IMAGE_PATTERN = re.compile(r"!\[[^\]]*\]\((data:image/[^)]+)\)")
HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)


def validate_max_depth(max_depth: int) -> None:
    """Validate that max_depth is non-negative.

    Raises:
        ValueError: If max_depth is negative.
    """
    if max_depth < 0:
        raise ValueError("max_depth must be a non-negative integer.")


def create_full_document_section(
    content: List[ContentBlock], title: str = "Document"
) -> List[FileSection]:
    """Create a single section containing the full document content."""
    return [FileSection(level=0, title=title, content=content)]


def _normalize_title(title: str) -> str:
    """Normalize a title for comparison."""
    return title.lower().strip()


def extract_content_blocks(
    md_text: str, doc: pymupdf.Document, include_images: bool = True
) -> List[ContentBlock]:
    """Convert pymupdf4llm markdown to alternating text/image blocks.

    pymupdf4llm 1.27+ embeds images in-place as ``data:image/...;base64,...``
    URLs at their visual document positions. We split the markdown at each
    image match and emit alternating ``TextBlock`` / ``ImageBlock`` entries
    that preserve the natural document order.

    The previous implementation tried to re-interleave images using pymupdf's
    raster-block y-positions (under the assumption that pymupdf4llm appended
    images at the end). Real books contain vector diagrams that pymupdf4llm
    rasterizes — those produce a markdown image but no raster block, so the
    counts diverge and the old fallback dumped every image at the end of one
    monolithic TextBlock, after which downstream section splitting silently
    dropped them all (audit: see GitHub issue thread on intro-networking.pdf).
    Trusting the markdown's inline positions is both simpler and correct.

    The ``doc`` parameter is kept in the signature for compatibility with
    callers; it is no longer needed for ordering.
    """
    del doc  # retained for backwards-compatible signature

    image_matches = list(IMAGE_PATTERN.finditer(md_text))

    # Fast path: no images present, or images explicitly excluded.
    if not image_matches or not include_images:
        text = IMAGE_PATTERN.sub("", md_text).strip()
        if text:
            return [TextBlock(text=text)]
        return []

    result: List[ContentBlock] = []
    cursor = 0
    for match in image_matches:
        text_before = md_text[cursor:match.start()].strip()
        if text_before:
            result.append(TextBlock(text=text_before))
        result.append(ImageBlock(image_url=match.group(1)))
        cursor = match.end()

    text_after = md_text[cursor:].strip()
    if text_after:
        result.append(TextBlock(text=text_after))

    return result


def split_content_by_headings(
    content_blocks: List[ContentBlock],
    toc: List[Tuple[int, str, int]],
    max_depth: int,
) -> List[FileSection]:
    """Split content blocks into sections based on headings."""
    if max_depth == 0:
        return create_full_document_section(content_blocks)

    toc_levels = {_normalize_title(title): level for level, title, _ in toc}

    full_text = ""
    for block in content_blocks:
        if isinstance(block, TextBlock):
            full_text += block.text + "\n"

    matches = list(HEADING_PATTERN.finditer(full_text))

    if not matches:
        return create_full_document_section(content_blocks)

    sections: List[FileSection] = []

    for i, match in enumerate(matches):
        md_level = len(match.group(1))
        title = match.group(2).strip()
        level = toc_levels.get(_normalize_title(title), md_level)

        if level > max_depth:
            continue

        content_start = match.end()
        content_end = len(full_text)

        for j in range(i + 1, len(matches)):
            next_match = matches[j]
            next_md_level = len(next_match.group(1))
            next_title = next_match.group(2).strip()
            next_level = toc_levels.get(_normalize_title(next_title), next_md_level)

            if next_level <= max_depth:
                content_end = next_match.start()
                break

        section_text = full_text[content_start:content_end].strip()

        section_content: List[ContentBlock] = []
        if section_text:
            section_content.append(TextBlock(text=section_text))

        sections.append(FileSection(level=level, title=title, content=section_content))

    if not sections:
        return create_full_document_section(content_blocks)

    return sections


def build_toc_heading_map(toc: list) -> dict:
    """Build a map of page numbers to TOC headings."""
    heading_map = {}
    for level, title, page_num in toc:
        if page_num not in heading_map:
            heading_map[page_num] = []
        heading_map[page_num].append((level, title))
    return heading_map
