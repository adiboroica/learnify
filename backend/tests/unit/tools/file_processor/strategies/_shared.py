"""Shared test data and utilities for extractor strategy tests."""

from io import BytesIO
from typing import List

import pytest
from PIL import Image

from tools.file_processor.interface import FileExtractor
from tools.file_processor.models import ContentBlock, TextBlock, ImageBlock

# Test content constants
TITLE_CH1 = "Chapter 1"
CONTENT_CH1 = "Content of Chapter 1."
TITLE_CH1_1 = "Section 1.1"
CONTENT_CH1_1 = "Content of Section 1.1."
TITLE_CH1_1_1 = "Subsection 1.1.1"
CONTENT_CH1_1_1 = "Content of Subsection 1.1.1."
TITLE_CH2 = "Chapter 2"
CONTENT_CH2 = "Content of Chapter 2."
TITLE_CH2_1 = "Section 2.1"
CONTENT_CH2_1 = "Content of Section 2.1."

ALL_CONTENT = [CONTENT_CH1, CONTENT_CH1_1, CONTENT_CH1_1_1, CONTENT_CH2, CONTENT_CH2_1]

CONTENT_BY_DEPTH = {
    1: [[CONTENT_CH1, CONTENT_CH1_1, CONTENT_CH1_1_1], [CONTENT_CH2, CONTENT_CH2_1]],
    2: [[CONTENT_CH1], [CONTENT_CH1_1, CONTENT_CH1_1_1], [CONTENT_CH2], [CONTENT_CH2_1]],
    3: [[CONTENT_CH1], [CONTENT_CH1_1], [CONTENT_CH1_1_1], [CONTENT_CH2], [CONTENT_CH2_1]],
}


# Content block helpers

def get_text_from_blocks(content_blocks: List[ContentBlock]) -> str:
    return "\n".join(b.text for b in content_blocks if isinstance(b, TextBlock))


def has_image_block(content_blocks: List[ContentBlock]) -> bool:
    return any(isinstance(b, ImageBlock) for b in content_blocks)


def count_image_blocks(content_blocks: List[ContentBlock]) -> int:
    return sum(1 for b in content_blocks if isinstance(b, ImageBlock))


def text_in_blocks(content_blocks: List[ContentBlock], text: str) -> bool:
    return any(isinstance(b, TextBlock) and text in b.text for b in content_blocks)


# Assertion helpers

def check_extract_with_negative_depth(extractor: FileExtractor):
    with pytest.raises(ValueError):
        extractor.extract_text_by_sections(max_depth=-1)


def check_extract(extractor: FileExtractor, depth: int, expected_content: list[list[str]]):
    sections = extractor.extract_text_by_sections(max_depth=depth)
    section_texts = [get_text_from_blocks(s.content) for s in sections]

    assert len(section_texts) == len(expected_content), \
        f"Expected {len(expected_content)} sections, got {len(section_texts)}"

    for idx, content_snippets in enumerate(expected_content):
        sec = section_texts[idx]
        for snippet in content_snippets:
            assert snippet in sec, f"'{snippet}' missing from section {idx}"


def check_extract_with_no_section(extractor: FileExtractor):
    check_extract(extractor, depth=0, expected_content=[ALL_CONTENT])


def check_extract_with_depth_0(extractor: FileExtractor):
    check_extract(extractor, depth=0, expected_content=[ALL_CONTENT])


def check_extract_with_given_depths(extractor: FileExtractor):
    for depth, expected in CONTENT_BY_DEPTH.items():
        check_extract(extractor, depth, expected)


# Image helpers

def create_test_png(width: int = 100, height: int = 100, color: str = "red") -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def create_test_jpeg(width: int = 100, height: int = 100, color: str = "blue") -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def check_image_embedded(content_blocks: List[ContentBlock]) -> None:
    assert has_image_block(content_blocks), "Expected ImageBlock not found"


def check_image_not_embedded(content_blocks: List[ContentBlock]) -> None:
    assert not has_image_block(content_blocks), "Unexpected ImageBlock found"


def check_image_mime_type(content_blocks: List[ContentBlock], expected_mime: str) -> None:
    for b in content_blocks:
        if isinstance(b, ImageBlock) and b.image_url.startswith(f"data:{expected_mime}"):
            return
    raise AssertionError(f"No ImageBlock with MIME type '{expected_mime}' found")


def get_first_image_mime_type(content_blocks: List[ContentBlock]) -> str | None:
    for b in content_blocks:
        if isinstance(b, ImageBlock) and b.image_url.startswith("data:"):
            start = len("data:")
            end = b.image_url.find(";", start)
            if end != -1:
                return b.image_url[start:end]
    return None


def check_content_order(content_blocks: List[ContentBlock], items: list[str]) -> None:
    """Assert items appear in content blocks in order.
    For "IMAGE" marker, checks an ImageBlock appears at that position.
    """
    flat: list = []
    for b in content_blocks:
        if isinstance(b, TextBlock):
            flat.append(b.text)
        elif isinstance(b, ImageBlock):
            flat.append(b)

    item_idx = 0
    for content_item in flat:
        if item_idx >= len(items):
            break
        current = items[item_idx]
        if current == "IMAGE":
            if isinstance(content_item, ImageBlock):
                item_idx += 1
        elif isinstance(content_item, str) and current in content_item:
            item_idx += 1

    assert item_idx == len(items), \
        f"Items not found in order. Found {item_idx}/{len(items)} items."


def check_metadata(extractor: FileExtractor, expected_title, expected_author):
    metadata = extractor.get_metadata()
    assert metadata.title == expected_title
    assert metadata.author == expected_author
