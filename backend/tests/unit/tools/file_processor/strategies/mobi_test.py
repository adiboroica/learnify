"""Unit tests for the MOBI extractor strategy."""

from pathlib import Path

import pytest
import pymupdf

from tools.file_processor.strategies.mobi import MobiExtractor
from tests.unit.tools.file_processor.strategies._shared import (
    TITLE_CH1, TITLE_CH1_1, TITLE_CH1_1_1, TITLE_CH2, TITLE_CH2_1,
    CONTENT_CH1, CONTENT_CH1_1, CONTENT_CH1_1_1, CONTENT_CH2, CONTENT_CH2_1,
    check_extract_with_negative_depth,
    check_extract_with_depth_0,
    check_extract_with_given_depths,
    check_extract_with_no_section,
    check_image_embedded,
    check_image_not_embedded,
    check_content_order,
    check_metadata,
    create_test_png,
    count_image_blocks,
)


def _save_as_mobi(doc, path: Path):
    """Save pymupdf doc as PDF then rename to .mobi for testing."""
    pdf_path = path.with_suffix(".pdf")
    doc.save(pdf_path)
    doc.close()
    pdf_path.rename(path)


def create_mobi_with_toc(path: Path) -> None:
    doc = pymupdf.open()

    page1 = doc.new_page()
    page1.insert_text((72, 50), TITLE_CH1, fontsize=16)
    page1.insert_text((72, 80), CONTENT_CH1)

    page2 = doc.new_page()
    page2.insert_text((72, 50), TITLE_CH1_1, fontsize=14)
    page2.insert_text((72, 80), CONTENT_CH1_1)

    page3 = doc.new_page()
    page3.insert_text((72, 50), TITLE_CH1_1_1, fontsize=12)
    page3.insert_text((72, 80), CONTENT_CH1_1_1)

    page4 = doc.new_page()
    page4.insert_text((72, 50), TITLE_CH2, fontsize=16)
    page4.insert_text((72, 80), CONTENT_CH2)

    page5 = doc.new_page()
    page5.insert_text((72, 50), TITLE_CH2_1, fontsize=14)
    page5.insert_text((72, 80), CONTENT_CH2_1)

    doc.set_toc([
        (1, TITLE_CH1, 1),
        (2, TITLE_CH1_1, 2),
        (3, TITLE_CH1_1_1, 3),
        (1, TITLE_CH2, 4),
        (2, TITLE_CH2_1, 5),
    ])

    _save_as_mobi(doc, path)


def create_mobi_without_toc(path: Path) -> None:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), CONTENT_CH1)
    doc.new_page().insert_text((72, 72), CONTENT_CH1_1)
    doc.new_page().insert_text((72, 72), CONTENT_CH1_1_1)
    doc.new_page().insert_text((72, 72), CONTENT_CH2)
    doc.new_page().insert_text((72, 72), CONTENT_CH2_1)
    _save_as_mobi(doc, path)


# Mirror of pdf_test's printed-TOC fixture — see comments there.
PRINTED_TOC_CHAPTERS = [
    ("Introduction", "Body of the introduction chapter — discusses the why this matters."),
    ("Network Architecture", "Body of the architecture chapter — layer overview and the stack model."),
    ("Link Layer", "Body of the link layer chapter — physical and framing details and MAC addresses."),
    ("Transport Layer", "Body of the transport chapter — TCP, UDP, and reliability semantics."),
    ("Wrap Up", "Body of the wrap-up chapter — concluding thoughts and acknowledgements."),
]


def create_mobi_with_printed_toc(path: Path) -> None:
    doc = pymupdf.open()

    toc_page = doc.new_page()
    toc_page.insert_text((72, 50), "Table of Contents", fontsize=18)
    for i, (title, _) in enumerate(PRINTED_TOC_CHAPTERS):
        toc_page.insert_text(
            (72, 90 + i * 30),
            f"{title} . . . . . . . . . . . . . . . . . . . . . . . . . . {i + 2}",
            fontsize=11,
        )

    bookmarks: list[tuple[int, str, int]] = []
    for i, (title, body) in enumerate(PRINTED_TOC_CHAPTERS):
        page = doc.new_page()
        page.insert_text((72, 50), title, fontsize=16)
        page.insert_text((72, 90), body)
        bookmarks.append((1, title, i + 2))

    doc.set_toc(bookmarks)
    _save_as_mobi(doc, path)


def _insert_wrapped_text(page, y: int, text: str) -> None:
    page.insert_textbox(pymupdf.Rect(72, y, 520, y + 140), text, fontsize=11)


def create_mobi_with_split_headings_and_late_toc_table(path: Path) -> None:
    doc = pymupdf.open()

    page = doc.new_page()
    page.insert_text((72, 50), "PART 1", fontsize=16)
    page.insert_text((72, 90), "Split Heading Test", fontsize=16)
    _insert_wrapped_text(
        page,
        130,
        "Part opener text that belongs before the first chapter. " * 4,
    )

    page = doc.new_page()
    page.insert_text((72, 50), "CHAPTER 1.1", fontsize=16)
    page.insert_text((72, 90), "Alpha", fontsize=16)
    _insert_wrapped_text(
        page,
        130,
        "Alpha body text that should belong to the alpha chapter. " * 12,
    )

    page = doc.new_page()
    page.insert_text((72, 50), "CHAPTER 1.2", fontsize=16)
    page.insert_text((72, 90), "Beta", fontsize=16)
    _insert_wrapped_text(
        page,
        130,
        "Beta body text that should belong to the beta chapter. " * 12,
    )

    page = doc.new_page()
    page.insert_text((72, 50), "Back Matter", fontsize=16)
    _insert_wrapped_text(
        page,
        90,
        "|Chapter 1.1: Alpha|2|\n|Chapter 1.2: Beta|3|",
    )

    doc.set_toc([
        (1, "Part 1: Split Heading Test", 1),
        (2, "Chapter 1.1: Alpha", 2),
        (2, "Chapter 1.2: Beta", 3),
        (1, "Back Matter", 4),
    ])
    _save_as_mobi(doc, path)


def create_mobi_with_multiline_toc_heading(path: Path) -> None:
    doc = pymupdf.open()

    page = doc.new_page()
    page.insert_text((72, 50), "Long Heading Main", fontsize=16)
    page.insert_text((72, 90), "Trailing Fragment", fontsize=16)
    _insert_wrapped_text(page, 130, "Body begins here and should not include title fragments. " * 4)

    doc.set_toc([(1, "Long Heading Main Trailing Fragment", 1)])
    _save_as_mobi(doc, path)


# Mirror of pdf_test's multi-chapter image fixture — same regression guard
# applied to the MOBI code path (which shares `_pymupdf_base`).
MULTI_CHAPTER_IMAGE_FIXTURE: list[tuple[str, str, str]] = [
    ("Alpha", "Body of the alpha chapter.", "red"),
    ("Beta", "Body of the beta chapter.", "green"),
    ("Gamma", "Body of the gamma chapter.", "blue"),
]


def create_mobi_multi_chapter_with_image_per_chapter(path: Path) -> None:
    doc = pymupdf.open()

    bookmarks: list[tuple[int, str, int]] = []
    for i, (title, body, color) in enumerate(MULTI_CHAPTER_IMAGE_FIXTURE):
        page = doc.new_page()
        page.insert_text((72, 50), title, fontsize=16)
        page.insert_text((72, 90), body)
        page.insert_image(
            pymupdf.Rect(72, 130, 172, 230),
            stream=create_test_png(color=color),
        )
        bookmarks.append((1, title, i + 1))

    doc.set_toc(bookmarks)
    _save_as_mobi(doc, path)


class TestMobiSectionExtraction:
    def test_negative_depth_raises(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        create_mobi_with_toc(mobi_path)
        check_extract_with_negative_depth(MobiExtractor(str(mobi_path)))

    def test_no_toc_returns_full_document(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        create_mobi_without_toc(mobi_path)
        check_extract_with_no_section(MobiExtractor(str(mobi_path)))

    def test_depth_0_returns_full_document(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        create_mobi_with_toc(mobi_path)
        check_extract_with_depth_0(MobiExtractor(str(mobi_path)))

    def test_depths_1_2_3(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        create_mobi_with_toc(mobi_path)
        check_extract_with_given_depths(MobiExtractor(str(mobi_path)))


class TestMobiSplitWithPrintedToc:
    """Regression mirror of TestPdfSplitWithPrintedToc — see pdf_test.py."""

    def test_chapter_content_routes_to_correct_section(self, tmp_path):
        from tools.file_processor.models import TextBlock

        mobi_path = tmp_path / "with-printed-toc.mobi"
        create_mobi_with_printed_toc(mobi_path)

        sections = MobiExtractor(str(mobi_path)).extract_text_by_sections(max_depth=1)

        assert len(sections) == len(PRINTED_TOC_CHAPTERS)

        for s in sections:
            body = "".join(b.text for b in s.content if isinstance(b, TextBlock))
            assert len(body) > 50, (
                f"section {s.title!r} got {len(body)} chars — printed-TOC bug regressed"
            )

        last_body = "".join(
            b.text for b in sections[-1].content if isinstance(b, TextBlock)
        )
        total = sum(
            len(b.text)
            for s in sections
            for b in s.content
            if isinstance(b, TextBlock)
        )
        assert last_body, "last section had no body text"
        assert len(last_body) < total * 0.6, (
            f"last section absorbed {len(last_body)}/{total} chars — printed-TOC bug regressed"
        )

    def test_section_titles_not_consumed_from_printed_toc(self, tmp_path):
        from tools.file_processor.models import TextBlock

        mobi_path = tmp_path / "with-printed-toc.mobi"
        create_mobi_with_printed_toc(mobi_path)

        sections = MobiExtractor(str(mobi_path)).extract_text_by_sections(max_depth=1)

        for s in sections:
            body = "".join(b.text for b in s.content if isinstance(b, TextBlock))
            assert " . . . " not in body, (
                f"section {s.title!r} contains TOC leader text — printed-TOC bug regressed"
            )


class TestMobiSplitWithPageAnchoredToc:
    def test_split_rendered_headings_do_not_match_late_toc_table(self, tmp_path):
        from tools.file_processor.models import TextBlock

        mobi_path = tmp_path / "split-heading-late-table.mobi"
        create_mobi_with_split_headings_and_late_toc_table(mobi_path)

        sections = MobiExtractor(str(mobi_path)).extract_text_by_sections(
            max_depth=2,
            include_images=False,
        )
        by_title = {
            s.title: "".join(b.text for b in s.content if isinstance(b, TextBlock))
            for s in sections
        }

        assert len(sections) == 4
        assert "Part opener text" in by_title["Part 1: Split Heading Test"]
        assert "Alpha body text" in by_title["Chapter 1.1: Alpha"]
        assert "Beta body text" in by_title["Chapter 1.2: Beta"]
        assert "|" not in by_title["Chapter 1.1: Alpha"]
        assert "|" not in by_title["Chapter 1.2: Beta"]

    def test_multiline_toc_heading_is_fully_consumed(self, tmp_path):
        from tools.file_processor.models import TextBlock

        mobi_path = tmp_path / "multiline-heading.mobi"
        create_mobi_with_multiline_toc_heading(mobi_path)

        sections = MobiExtractor(str(mobi_path)).extract_text_by_sections(
            max_depth=1,
            include_images=False,
        )
        body = "".join(b.text for b in sections[0].content if isinstance(b, TextBlock))

        assert len(sections) == 1
        assert sections[0].title == "Long Heading Main Trailing Fragment"
        assert "Body begins here" in body
        assert "Long Heading Main" not in body
        assert "Trailing Fragment" not in body
        assert not body.lstrip().startswith("#")


class TestMobiImagesAcrossChapters:
    """Mirror of TestPdfImagesAcrossChapters — same regression guard for MOBI."""

    def test_each_chapter_owns_exactly_one_image(self, tmp_path):
        mobi_path = tmp_path / "multi-chapter-with-images.mobi"
        create_mobi_multi_chapter_with_image_per_chapter(mobi_path)

        sections = MobiExtractor(str(mobi_path)).extract_text_by_sections(
            max_depth=1, include_images=True
        )

        assert len(sections) == len(MULTI_CHAPTER_IMAGE_FIXTURE)
        per_section = [count_image_blocks(s.content) for s in sections]
        assert per_section == [1] * len(MULTI_CHAPTER_IMAGE_FIXTURE), (
            f"Images mis-distributed across chapters: {per_section} "
            f"(image-dropping regression — see utils.extract_content_blocks)"
        )

    def test_no_chapter_loses_its_image(self, tmp_path):
        mobi_path = tmp_path / "multi-chapter-with-images.mobi"
        create_mobi_multi_chapter_with_image_per_chapter(mobi_path)

        sections = MobiExtractor(str(mobi_path)).extract_text_by_sections(
            max_depth=1, include_images=True
        )

        for s in sections:
            check_image_embedded(s.content)


class TestMobiMetadata:
    def test_extracts_title_and_author(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Content")
        doc.set_metadata({"title": "Test Title", "author": "Test Author"})
        _save_as_mobi(doc, mobi_path)

        check_metadata(MobiExtractor(str(mobi_path)), "Test Title", "Test Author")

    def test_missing_metadata(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Content")
        _save_as_mobi(doc, mobi_path)

        check_metadata(MobiExtractor(str(mobi_path)), None, None)


class TestMobiImageExtraction:
    def test_include_images_true(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Text with image")
        page.insert_image(pymupdf.Rect(72, 100, 172, 200), stream=create_test_png())
        _save_as_mobi(doc, mobi_path)

        sections = MobiExtractor(str(mobi_path)).extract_text_by_sections(include_images=True)
        check_image_embedded(sections[0].content)

    def test_include_images_false(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Text with image")
        page.insert_image(pymupdf.Rect(72, 100, 172, 200), stream=create_test_png())
        _save_as_mobi(doc, mobi_path)

        sections = MobiExtractor(str(mobi_path)).extract_text_by_sections(include_images=False)
        check_image_not_embedded(sections[0].content)

    def test_content_order(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "BeforeImage")
        page.insert_image(pymupdf.Rect(72, 120, 172, 220), stream=create_test_png())
        page.insert_text((72, 270), "AfterImage")
        _save_as_mobi(doc, mobi_path)

        sections = MobiExtractor(str(mobi_path)).extract_text_by_sections(include_images=True)
        check_image_embedded(sections[0].content)
        check_content_order(sections[0].content, ["BeforeImage", "IMAGE", "AfterImage"])

    def test_multiple_images(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "First")
        page.insert_image(pymupdf.Rect(72, 120, 172, 200), stream=create_test_png(color="red"))
        page.insert_text((72, 250), "Second")
        page.insert_image(pymupdf.Rect(72, 300, 172, 380), stream=create_test_png(color="blue"))
        page.insert_text((72, 430), "Third")
        _save_as_mobi(doc, mobi_path)

        sections = MobiExtractor(str(mobi_path)).extract_text_by_sections(include_images=True)
        assert count_image_blocks(sections[0].content) == 2
        check_content_order(sections[0].content, ["First", "IMAGE", "Second", "IMAGE", "Third"])


class TestMobiErrorHandling:
    def test_corrupt_file(self, tmp_path):
        mobi_path = tmp_path / "corrupt.mobi"
        mobi_path.write_bytes(b"not a valid mobi")
        with pytest.raises(Exception):
            MobiExtractor(str(mobi_path)).extract_text_by_sections()

    def test_empty_file(self, tmp_path):
        mobi_path = tmp_path / "empty.mobi"
        mobi_path.write_bytes(b"")
        with pytest.raises(Exception):
            MobiExtractor(str(mobi_path)).extract_text_by_sections()

    def test_nonexistent_file(self, tmp_path):
        with pytest.raises(Exception):
            MobiExtractor(str(tmp_path / "nope.mobi")).extract_text_by_sections()
