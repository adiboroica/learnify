"""Unit tests for file processor utility functions."""

from pathlib import Path

import pytest
import pymupdf

from tools.file_processor.utils import (
    validate_max_depth,
    create_full_document_section,
    _normalize_title,
    extract_content_blocks,
    split_content_by_headings,
    build_toc_heading_map,
)
from tools.file_processor.models import TextBlock, ImageBlock


class TestValidateMaxDepth:
    def test_zero_is_valid(self):
        validate_max_depth(0)

    def test_positive_is_valid(self):
        validate_max_depth(1)
        validate_max_depth(10)
        validate_max_depth(100)

    def test_negative_raises(self):
        with pytest.raises(ValueError):
            validate_max_depth(-1)


class TestCreateFullDocumentSection:
    def test_creates_single_section(self):
        content = [TextBlock(text="Hello world")]
        sections = create_full_document_section(content)
        assert len(sections) == 1
        assert sections[0].level == 0
        assert sections[0].title == "Document"
        assert sections[0].content == content

    def test_custom_title(self):
        content = [TextBlock(text="Test")]
        sections = create_full_document_section(content, title="Custom Title")
        assert sections[0].title == "Custom Title"

    def test_empty_content(self):
        sections = create_full_document_section([])
        assert len(sections) == 1
        assert sections[0].content == []

    def test_mixed_content_blocks(self):
        content = [
            TextBlock(text="Before"),
            ImageBlock(image_url="data:image/png;base64,abc"),
            TextBlock(text="After"),
        ]
        sections = create_full_document_section(content)
        assert len(sections[0].content) == 3


class TestNormalizeTitle:
    def test_lowercase(self):
        assert _normalize_title("HELLO") == "hello"
        assert _normalize_title("HeLLo WoRLd") == "hello world"

    def test_strips_whitespace(self):
        assert _normalize_title("  hello  ") == "hello"
        assert _normalize_title("\t\nhello\t\n") == "hello"

    def test_preserves_internal_spaces(self):
        assert _normalize_title("hello world") == "hello world"

    def test_special_characters(self):
        assert _normalize_title("Hello! @#$%") == "hello! @#$%"

    def test_empty_string(self):
        assert _normalize_title("") == ""


class TestBuildTocHeadingMap:
    def test_empty_toc(self):
        assert build_toc_heading_map([]) == {}

    def test_single_entry(self):
        toc = [(1, "Chapter 1", 1)]
        result = build_toc_heading_map(toc)
        assert result == {1: [(1, "Chapter 1")]}

    def test_multiple_entries_same_page(self):
        toc = [(1, "Chapter 1", 1), (2, "Section 1.1", 1)]
        result = build_toc_heading_map(toc)
        assert result == {1: [(1, "Chapter 1"), (2, "Section 1.1")]}

    def test_multiple_entries_different_pages(self):
        toc = [(1, "Chapter 1", 1), (1, "Chapter 2", 5), (2, "Section 2.1", 6)]
        result = build_toc_heading_map(toc)
        assert result == {
            1: [(1, "Chapter 1")],
            5: [(1, "Chapter 2")],
            6: [(2, "Section 2.1")],
        }

    def test_preserves_order(self):
        toc = [(1, "First", 1), (2, "Second", 1), (3, "Third", 1)]
        result = build_toc_heading_map(toc)
        assert result[1] == [(1, "First"), (2, "Second"), (3, "Third")]


class TestExtractContentBlocks:
    def test_text_only(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Hello world")
        doc.save(pdf_path)
        doc.close()

        doc = pymupdf.open(pdf_path)
        result = extract_content_blocks("Hello world", doc, include_images=True)
        doc.close()

        assert len(result) == 1
        assert isinstance(result[0], TextBlock)
        assert "Hello world" in result[0].text

    def test_include_images_false_strips_images(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Text content")
        doc.save(pdf_path)
        doc.close()

        doc = pymupdf.open(pdf_path)
        md_text = "Text content ![alt](data:image/png;base64,abc123)"
        result = extract_content_blocks(md_text, doc, include_images=False)
        doc.close()

        assert len(result) == 1
        assert isinstance(result[0], TextBlock)
        assert "data:image" not in result[0].text

    def test_empty_text(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page()
        doc.save(pdf_path)
        doc.close()

        doc = pymupdf.open(pdf_path)
        result = extract_content_blocks("", doc, include_images=True)
        doc.close()
        assert result == []

    def test_whitespace_only(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page()
        doc.save(pdf_path)
        doc.close()

        doc = pymupdf.open(pdf_path)
        result = extract_content_blocks("   \n\n   ", doc, include_images=True)
        doc.close()
        assert result == []


class TestExtractContentBlocksImagePositioning:
    """Regression tests for inline-image positioning.

    The previous implementation had a count-mismatch fallback path that
    triggered whenever pymupdf4llm emitted a different number of inline images
    than pymupdf classified as raster blocks (e.g. vector diagrams that
    pymupdf4llm rasterizes — common in real books). The fallback dumped every
    image at the end of one big TextBlock; downstream section-splitting then
    silently dropped them all because every image's "preceding TextBlock"
    started at offset 0, before any section's content range.

    The current implementation trusts the markdown's inline image positions
    directly. These tests guard against re-introducing the count-mismatch
    fallback or any other layout that loses or reorders images.
    """

    def test_image_in_middle_produces_text_image_text_in_order(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page()
        doc.save(pdf_path)
        doc.close()

        doc = pymupdf.open(pdf_path)
        md = "Before\n\n![](data:image/png;base64,IMG)\n\nAfter"
        result = extract_content_blocks(md, doc, include_images=True)
        doc.close()

        assert len(result) == 3
        assert isinstance(result[0], TextBlock)
        assert "Before" in result[0].text
        assert isinstance(result[1], ImageBlock)
        assert result[1].image_url == "data:image/png;base64,IMG"
        assert isinstance(result[2], TextBlock)
        assert "After" in result[2].text

    def test_image_at_start_produces_image_then_text(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page()
        doc.save(pdf_path)
        doc.close()

        doc = pymupdf.open(pdf_path)
        md = "![](data:image/png;base64,FIRST)\n\nText that follows"
        result = extract_content_blocks(md, doc, include_images=True)
        doc.close()

        assert len(result) == 2
        assert isinstance(result[0], ImageBlock)
        assert result[0].image_url == "data:image/png;base64,FIRST"
        assert isinstance(result[1], TextBlock)
        assert "Text that follows" in result[1].text

    def test_image_at_end_produces_text_then_image(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page()
        doc.save(pdf_path)
        doc.close()

        doc = pymupdf.open(pdf_path)
        md = "Some text\n\n![](data:image/png;base64,LAST)"
        result = extract_content_blocks(md, doc, include_images=True)
        doc.close()

        assert len(result) == 2
        assert isinstance(result[0], TextBlock)
        assert "Some text" in result[0].text
        assert isinstance(result[1], ImageBlock)
        assert result[1].image_url == "data:image/png;base64,LAST"

    def test_multiple_images_preserve_natural_order(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page()
        doc.save(pdf_path)
        doc.close()

        doc = pymupdf.open(pdf_path)
        md = (
            "Para 1\n\n"
            "![](data:image/png;base64,A)\n\n"
            "Para 2\n\n"
            "![](data:image/png;base64,B)\n\n"
            "Para 3\n\n"
            "![](data:image/png;base64,C)\n\n"
            "Para 4"
        )
        result = extract_content_blocks(md, doc, include_images=True)
        doc.close()

        image_urls = [b.image_url for b in result if isinstance(b, ImageBlock)]
        assert image_urls == [
            "data:image/png;base64,A",
            "data:image/png;base64,B",
            "data:image/png;base64,C",
        ]
        text_blocks = [b for b in result if isinstance(b, TextBlock)]
        assert len(text_blocks) == 4
        assert "Para 1" in text_blocks[0].text
        assert "Para 2" in text_blocks[1].text
        assert "Para 3" in text_blocks[2].text
        assert "Para 4" in text_blocks[3].text

    def test_doc_with_no_raster_blocks_keeps_all_inline_images(self):
        """The exact bug shape reported on intro-networking.pdf:
        pymupdf4llm rasterizes vector diagrams, producing inline base64 images
        in the markdown that pymupdf does NOT classify as raster blocks.
        The previous count-mismatch fallback dropped them all; the new
        implementation trusts the markdown's positions regardless of doc shape.
        """
        doc = pymupdf.open()  # zero pages → zero raster blocks
        md = (
            "Chapter 1\n\nIntro text.\n\n"
            "![](data:image/png;base64,IMG1)\n\n"
            "More about chapter 1.\n\n"
            "![](data:image/png;base64,IMG2)\n\n"
            "Chapter 2\n\nDifferent content.\n\n"
            "![](data:image/png;base64,IMG3)\n\n"
            "Closing remarks."
        )
        result = extract_content_blocks(md, doc, include_images=True)
        doc.close()

        image_urls = [b.image_url for b in result if isinstance(b, ImageBlock)]
        assert image_urls == [
            "data:image/png;base64,IMG1",
            "data:image/png;base64,IMG2",
            "data:image/png;base64,IMG3",
        ]
        # Texts must split into multiple blocks at image boundaries — never a
        # single monolithic TextBlock followed by all images.
        text_blocks = [b for b in result if isinstance(b, TextBlock)]
        assert len(text_blocks) >= 3


class TestSplitContentByHeadings:
    def test_max_depth_zero_returns_full_document(self):
        content = [TextBlock(text="# Chapter 1\n\nContent")]
        toc = [(1, "Chapter 1", 1)]
        result = split_content_by_headings(content, toc, max_depth=0)
        assert len(result) == 1
        assert result[0].level == 0
        assert result[0].title == "Document"

    def test_no_headings_returns_full_document(self):
        content = [TextBlock(text="Just plain text without any headings")]
        result = split_content_by_headings(content, [], max_depth=1)
        assert len(result) == 1
        assert result[0].title == "Document"

    def test_splits_by_level_1(self):
        content = [TextBlock(text="# Chapter 1\n\nContent 1\n\n# Chapter 2\n\nContent 2")]
        toc = [(1, "Chapter 1", 1), (1, "Chapter 2", 1)]
        result = split_content_by_headings(content, toc, max_depth=1)
        assert len(result) == 2
        assert result[0].title == "Chapter 1"
        assert result[1].title == "Chapter 2"

    def test_max_depth_filters_deeper_levels(self):
        content = [TextBlock(text="# Chapter 1\n\nContent\n\n## Section 1.1\n\nMore content")]
        toc = [(1, "Chapter 1", 1), (2, "Section 1.1", 1)]
        result = split_content_by_headings(content, toc, max_depth=1)
        assert len(result) == 1
        assert result[0].title == "Chapter 1"

    def test_max_depth_2_includes_level_2(self):
        content = [TextBlock(text="# Chapter 1\n\nContent\n\n## Section 1.1\n\nMore")]
        toc = [(1, "Chapter 1", 1), (2, "Section 1.1", 1)]
        result = split_content_by_headings(content, toc, max_depth=2)
        assert len(result) == 2
        assert result[0].title == "Chapter 1"
        assert result[1].title == "Section 1.1"

    def test_uses_toc_level_over_markdown_level(self):
        content = [TextBlock(text="## Chapter 1\n\nContent")]
        toc = [(1, "Chapter 1", 1)]
        result = split_content_by_headings(content, toc, max_depth=1)
        assert len(result) == 1
        assert result[0].level == 1

    def test_content_assigned_to_correct_section(self):
        content = [TextBlock(text="# Ch1\n\nContent for Ch1\n\n# Ch2\n\nContent for Ch2")]
        toc = [(1, "Ch1", 1), (1, "Ch2", 1)]
        result = split_content_by_headings(content, toc, max_depth=1)
        assert "Content for Ch1" in result[0].content[0].text
        assert "Content for Ch2" in result[1].content[0].text
        assert "Content for Ch2" not in result[0].content[0].text

    def test_empty_content(self):
        result = split_content_by_headings([], [], max_depth=1)
        assert len(result) == 1
        assert result[0].title == "Document"
