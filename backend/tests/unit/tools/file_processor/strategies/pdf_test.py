"""Unit tests for the PDF extractor strategy."""

from pathlib import Path

import pytest
import pymupdf

from tools.file_processor.strategies.pdf import PdfExtractor
from tools.file_processor.strategies._pymupdf_base import _PageMarkdown
from tools.file_processor.models import ImageBlock
from tests.unit.tools.file_processor.strategies._shared import (
    TITLE_CH1, TITLE_CH1_1, TITLE_CH1_1_1, TITLE_CH2, TITLE_CH2_1,
    CONTENT_CH1, CONTENT_CH1_1, CONTENT_CH1_1_1, CONTENT_CH2, CONTENT_CH2_1,
    check_extract_with_negative_depth,
    check_extract_with_depth_0,
    check_extract_with_given_depths,
    check_extract_with_no_section,
    check_image_embedded,
    check_image_not_embedded,
    check_image_mime_type,
    get_first_image_mime_type,
    check_content_order,
    check_metadata,
    create_test_png,
    create_test_jpeg,
    count_image_blocks,
)


def create_pdf_with_toc(path: Path) -> None:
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

    doc.save(path)
    doc.close()


def create_pdf_without_toc(path: Path) -> None:
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), CONTENT_CH1)
    doc.new_page().insert_text((72, 72), CONTENT_CH1_1)
    doc.new_page().insert_text((72, 72), CONTENT_CH1_1_1)
    doc.new_page().insert_text((72, 72), CONTENT_CH2)
    doc.new_page().insert_text((72, 72), CONTENT_CH2_1)
    doc.save(path)
    doc.close()


# Real-world books print a Table of Contents at the start of the document.
# Each chapter title appears in the printed TOC (as plain body text with dot
# leaders) BEFORE it appears at the actual chapter heading. A naive
# str.find(title) implementation in _split_by_toc collapsed every section's
# boundary into the printed-TOC region and dumped the whole book body into
# the last section. This fixture reproduces that layout.
PRINTED_TOC_CHAPTERS = [
    ("Introduction", "Body of the introduction chapter — discusses the why this matters."),
    ("Network Architecture", "Body of the architecture chapter — layer overview and the stack model."),
    ("Link Layer", "Body of the link layer chapter — physical and framing details and MAC addresses."),
    ("Transport Layer", "Body of the transport chapter — TCP, UDP, and reliability semantics."),
    ("Wrap Up", "Body of the wrap-up chapter — concluding thoughts and acknowledgements."),
]


def create_pdf_with_printed_toc(path: Path) -> None:
    """Build a PDF whose first page is a printed TOC and whose later pages are
    the actual chapter bodies. The bookmark TOC (``doc.set_toc``) points at
    the chapter pages, not the printed-TOC page.
    """
    doc = pymupdf.open()

    # Page 1: printed TOC. Each row is "Title . . . . . page" — the same shape
    # pymupdf4llm renders as a markdown pipe table for real-world books.
    toc_page = doc.new_page()
    toc_page.insert_text((72, 50), "Table of Contents", fontsize=18)
    for i, (title, _) in enumerate(PRINTED_TOC_CHAPTERS):
        toc_page.insert_text(
            (72, 90 + i * 30),
            f"{title} . . . . . . . . . . . . . . . . . . . . . . . . . . {i + 2}",
            fontsize=11,
        )

    # Pages 2..N: actual chapter content, headings sized 16pt so pymupdf4llm
    # promotes them to markdown headings. Bodies kept under ~100 chars so the
    # text doesn't overflow the page bottom (pymupdf silently drops overflow,
    # which previously gave the regression test 0 chars to assert against).
    bookmarks: list[tuple[int, str, int]] = []
    for i, (title, body) in enumerate(PRINTED_TOC_CHAPTERS):
        page = doc.new_page()
        page.insert_text((72, 50), title, fontsize=16)
        page.insert_text((72, 90), body)
        bookmarks.append((1, title, i + 2))

    doc.set_toc(bookmarks)
    doc.save(path)
    doc.close()


def _insert_wrapped_text(page, y: int, text: str) -> None:
    page.insert_textbox(pymupdf.Rect(72, y, 520, y + 140), text, fontsize=11)


def create_pdf_with_split_headings_and_late_toc_table(path: Path) -> None:
    """Bookmark titles include a chapter prefix and subtitle, but the rendered
    page headings split those across two lines. The exact bookmark titles only
    appear later in a table, reproducing Clear-Thinking.pdf's failure mode.
    """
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
    doc.save(path)
    doc.close()


def create_pdf_with_same_page_toc_entries(path: Path) -> None:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 50), "Chapter 1", fontsize=16)
    _insert_wrapped_text(page, 85, "Chapter opener body. " * 8)
    page.insert_text((72, 200), "Section 1.1", fontsize=16)
    _insert_wrapped_text(page, 235, "Section body text. " * 8)

    doc.set_toc([
        (1, "Chapter 1", 1),
        (2, "Section 1.1", 1),
    ])
    doc.save(path)
    doc.close()


def create_pdf_with_multiline_toc_heading(path: Path) -> None:
    """Rendered heading is split across heading lines, while TOC stores one title."""
    doc = pymupdf.open()

    page = doc.new_page()
    page.insert_text((72, 50), "Long Heading Main", fontsize=16)
    page.insert_text((72, 90), "Trailing Fragment", fontsize=16)
    _insert_wrapped_text(page, 130, "Body begins here and should not include title fragments. " * 4)

    doc.set_toc([(1, "Long Heading Main Trailing Fragment", 1)])
    doc.save(path)
    doc.close()


# Multi-chapter book with one image per chapter — mirrors the shape of
# intro-networking.pdf and similar real-world books. Used to guard against
# the regression where extract_content_blocks's count-mismatch fallback
# orphaned every image, then _split_by_toc dropped them all.
MULTI_CHAPTER_IMAGE_FIXTURE: list[tuple[str, str, str]] = [
    ("Alpha", "Body of the alpha chapter.", "red"),
    ("Beta", "Body of the beta chapter.", "green"),
    ("Gamma", "Body of the gamma chapter.", "blue"),
]


def create_pdf_multi_chapter_with_image_per_chapter(path: Path) -> None:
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
    doc.save(path)
    doc.close()


class TestPdfSectionExtraction:
    def test_negative_depth_raises(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        create_pdf_with_toc(pdf_path)
        check_extract_with_negative_depth(PdfExtractor(str(pdf_path)))

    def test_no_toc_returns_full_document(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        create_pdf_without_toc(pdf_path)
        check_extract_with_no_section(PdfExtractor(str(pdf_path)))

    def test_depth_0_returns_full_document(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        create_pdf_with_toc(pdf_path)
        check_extract_with_depth_0(PdfExtractor(str(pdf_path)))

    def test_depths_1_2_3(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        create_pdf_with_toc(pdf_path)
        check_extract_with_given_depths(PdfExtractor(str(pdf_path)))


class TestPdfSplitWithPrintedToc:
    """Regression: previously, every chapter title's first occurrence was in
    the printed TOC (a plain-text table near the front of the document) so
    every section boundary collapsed near the top of the file and the actual
    book body fell into the last section. See `_pymupdf_base._heading_position`.
    """

    def test_chapter_content_routes_to_correct_section(self, tmp_path):
        from tools.file_processor.models import TextBlock

        pdf_path = tmp_path / "with-printed-toc.pdf"
        create_pdf_with_printed_toc(pdf_path)

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(max_depth=1)

        assert len(sections) == len(PRINTED_TOC_CHAPTERS)

        # Every chapter must own a non-trivial slice of its own body content.
        for s in sections:
            body = "".join(b.text for b in s.content if isinstance(b, TextBlock))
            assert len(body) > 50, (
                f"section {s.title!r} got {len(body)} chars — printed-TOC bug regressed"
            )

        # The last chapter must NOT swallow the entire document.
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
        """The printed TOC's dot-leader rows ("Chapter 2 . . . 13") must not
        appear inside a section's body content."""
        from tools.file_processor.models import TextBlock

        pdf_path = tmp_path / "with-printed-toc.pdf"
        create_pdf_with_printed_toc(pdf_path)

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(max_depth=1)

        for s in sections:
            body = "".join(b.text for b in s.content if isinstance(b, TextBlock))
            assert " . . . " not in body, (
                f"section {s.title!r} contains TOC leader text — printed-TOC bug regressed"
            )


class TestPdfSplitWithPageAnchoredToc:
    def test_split_rendered_headings_do_not_match_late_toc_table(self, tmp_path):
        from tools.file_processor.models import TextBlock

        pdf_path = tmp_path / "split-heading-late-table.pdf"
        create_pdf_with_split_headings_and_late_toc_table(pdf_path)

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(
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

    def test_same_page_toc_entries_split_by_heading_order(self, tmp_path):
        from tools.file_processor.models import TextBlock

        pdf_path = tmp_path / "same-page-toc.pdf"
        create_pdf_with_same_page_toc_entries(pdf_path)

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(
            max_depth=2,
            include_images=False,
        )
        by_title = {
            s.title: "".join(b.text for b in s.content if isinstance(b, TextBlock))
            for s in sections
        }

        assert len(sections) == 2
        assert "Chapter opener body" in by_title["Chapter 1"]
        assert "Section body text" not in by_title["Chapter 1"]
        assert "Section body text" in by_title["Section 1.1"]

    def test_multiline_toc_heading_is_fully_consumed(self, tmp_path):
        from tools.file_processor.models import TextBlock

        pdf_path = tmp_path / "multiline-heading.pdf"
        create_pdf_with_multiline_toc_heading(pdf_path)

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(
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

    def test_untagged_multiline_heading_fragment_is_consumed(self):
        from tools.file_processor.models import TextBlock

        first_line = "## **Long Heading Main** \n\n"
        trailing_fragment = "## **Trailing Fragment**\n\n"
        prefix = "Previous section tail.\n\n"
        body_text = "Body begins here and should not include title fragments."
        md_text = f"{prefix}{first_line}{trailing_fragment}{body_text}"
        page = _PageMarkdown(
            number=1,
            text=md_text,
            start=0,
            end=len(md_text),
            boxes=[
                {
                    "class": "section-header",
                    "pos": (len(prefix), len(prefix) + len(first_line)),
                }
            ],
        )

        sections = PdfExtractor("dummy.pdf")._split_page_chunks_by_toc(
            md_text,
            [page],
            [(1, "Long Heading Main Trailing Fragment", 1)],
            max_depth=1,
            doc=object(),
            include_images=False,
        )
        body = "".join(b.text for b in sections[0].content if isinstance(b, TextBlock))

        assert body == body_text

    def test_same_page_same_level_title_and_subtitle_are_merged(self):
        from tools.file_processor.models import TextBlock

        chapter_heading = "## **CHAPTER 1** \n\n## **THE NEW RULES** \n\n"
        subtitle_heading = "## **How to Become the Smartest Person in Any Room** \n\n"
        body_text = "Chapter body starts here and belongs to the chapter title."
        md_text = f"{chapter_heading}{subtitle_heading}{body_text}"
        page = _PageMarkdown(
            number=1,
            text=md_text,
            start=0,
            end=len(md_text),
            boxes=[
                {
                    "class": "section-header",
                    "pos": (0, len(chapter_heading)),
                },
                {
                    "class": "section-header",
                    "pos": (
                        len(chapter_heading),
                        len(chapter_heading) + len(subtitle_heading),
                    ),
                },
            ],
        )

        sections = PdfExtractor("dummy.pdf")._split_page_chunks_by_toc(
            md_text,
            [page],
            [
                (1, "CHAPTER 1 | THE NEW RULES", 1),
                (1, "How to Become the Smartest Person in Any Room", 1),
            ],
            max_depth=1,
            doc=object(),
            include_images=False,
        )

        assert [s.title for s in sections] == ["CHAPTER 1 | THE NEW RULES"]
        body = "".join(b.text for b in sections[0].content if isinstance(b, TextBlock))
        assert body == body_text

    def test_unmatched_grouped_same_page_subtitle_does_not_steal_page_prefix(self):
        from tools.file_processor.models import TextBlock

        reversal_heading = "## **REVERSAL** \n\n"
        page_one_text = f"{reversal_heading}Reversal body starts here."
        page_prefix = "Previous reversal tail continues at the top of the next page.\n\n"
        grouped_heading = (
            "## **TRANSGRESSIONS OF THE LAW** \n\n"
            "## **Transgression I** \n\n"
        )
        transgression_body = "Transgression story body belongs under the grouped title."
        page_two_text = f"{page_prefix}{grouped_heading}{transgression_body}"
        separator = "\n\n"
        md_text = f"{page_one_text}{separator}{page_two_text}"
        page_two_start = len(page_one_text) + len(separator)
        pages = [
            _PageMarkdown(
                number=1,
                text=page_one_text,
                start=0,
                end=len(page_one_text),
                boxes=[
                    {
                        "class": "section-header",
                        "pos": (0, len(reversal_heading)),
                    }
                ],
            ),
            _PageMarkdown(
                number=2,
                text=page_two_text,
                start=page_two_start,
                end=len(md_text),
                boxes=[
                    {
                        "class": "section-header",
                        "pos": (
                            len(page_prefix),
                            len(page_prefix) + len(grouped_heading),
                        ),
                    }
                ],
            ),
        ]

        sections = PdfExtractor("dummy.pdf")._split_page_chunks_by_toc(
            md_text,
            pages,
            [
                (1, "REVERSAL", 1),
                (1, "TRANSGRESSIONS OF THE LAW", 2),
                (1, "Transgression I", 2),
            ],
            max_depth=1,
            doc=object(),
            include_images=False,
        )

        by_title = {
            s.title: "".join(b.text for b in s.content if isinstance(b, TextBlock))
            for s in sections
        }

        assert [s.title for s in sections] == ["REVERSAL", "TRANSGRESSIONS OF THE LAW"]
        assert "Previous reversal tail" in by_title["REVERSAL"]
        assert transgression_body in by_title["TRANSGRESSIONS OF THE LAW"]


class TestPdfImagesAcrossChapters:
    """Regression: every chapter in a multi-chapter book with one image per
    chapter must own that image after extraction. The original bug (reported
    on intro-networking.pdf) had `extract_content_blocks` collapse all images
    into a single tail block via its count-mismatch fallback, after which
    `_split_by_toc` dropped them all.
    """

    def test_each_chapter_owns_exactly_one_image(self, tmp_path):
        pdf_path = tmp_path / "multi-chapter-with-images.pdf"
        create_pdf_multi_chapter_with_image_per_chapter(pdf_path)

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(
            max_depth=1, include_images=True
        )

        assert len(sections) == len(MULTI_CHAPTER_IMAGE_FIXTURE)
        per_section = [count_image_blocks(s.content) for s in sections]
        assert per_section == [1] * len(MULTI_CHAPTER_IMAGE_FIXTURE), (
            f"Images mis-distributed across chapters: {per_section} "
            f"(image-dropping regression — see utils.extract_content_blocks)"
        )

    def test_no_chapter_loses_its_image(self, tmp_path):
        pdf_path = tmp_path / "multi-chapter-with-images.pdf"
        create_pdf_multi_chapter_with_image_per_chapter(pdf_path)

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(
            max_depth=1, include_images=True
        )

        for s in sections:
            check_image_embedded(s.content)

    def test_frontmatter_image_before_first_toc_heading_is_preserved(self):
        from tools.file_processor.models import TextBlock

        prefix = (
            "Table of Contents\n"
            "Chapter 1 . . . . . . . . . . . . . . . . . . 3\n\n"
            "![](data:image/png;base64,FRONTMATTER)\n\n"
        )
        heading = "## **Chapter 1** \n\n"
        body = "Chapter body text starts here."
        md_text = f"{prefix}{heading}{body}"
        page = _PageMarkdown(
            number=1,
            text=md_text,
            start=0,
            end=len(md_text),
            boxes=[
                {
                    "class": "section-header",
                    "pos": (len(prefix), len(prefix) + len(heading)),
                }
            ],
        )

        sections = PdfExtractor("dummy.pdf")._split_page_chunks_by_toc(
            md_text,
            [page],
            [(1, "Chapter 1", 1)],
            max_depth=1,
            doc=object(),
            include_images=True,
        )

        body_text = "".join(
            block.text
            for block in sections[0].content
            if isinstance(block, TextBlock)
        )

        assert len(sections) == 1
        assert count_image_blocks(sections[0].content) == 1
        assert body in body_text
        assert "Table of Contents" not in body_text


class TestPdfImageExtraction:
    def test_include_images_true(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Text with image")
        page.insert_image(pymupdf.Rect(72, 100, 172, 200), stream=create_test_png())
        doc.save(pdf_path)
        doc.close()

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(include_images=True)
        check_image_embedded(sections[0].content)

    def test_include_images_false(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Text with image")
        page.insert_image(pymupdf.Rect(72, 100, 172, 200), stream=create_test_png())
        doc.save(pdf_path)
        doc.close()

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(include_images=False)
        check_image_not_embedded(sections[0].content)

    def test_content_order(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "BeforeImage")
        page.insert_image(pymupdf.Rect(72, 120, 172, 220), stream=create_test_png())
        page.insert_text((72, 270), "AfterImage")
        doc.save(pdf_path)
        doc.close()

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(include_images=True)
        check_image_embedded(sections[0].content)
        check_content_order(sections[0].content, ["BeforeImage", "IMAGE", "AfterImage"])

    def test_multiple_images(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "First")
        page.insert_image(pymupdf.Rect(72, 120, 172, 200), stream=create_test_png(color="red"))
        page.insert_text((72, 250), "Second")
        page.insert_image(pymupdf.Rect(72, 300, 172, 380), stream=create_test_png(color="blue"))
        page.insert_text((72, 430), "Third")
        doc.save(pdf_path)
        doc.close()

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(include_images=True)
        assert count_image_blocks(sections[0].content) == 2
        check_content_order(sections[0].content, ["First", "IMAGE", "Second", "IMAGE", "Third"])

    def test_png_mime_type(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Text")
        page.insert_image(pymupdf.Rect(72, 100, 172, 200), stream=create_test_png())
        doc.save(pdf_path)
        doc.close()

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(include_images=True)
        check_image_mime_type(sections[0].content, "image/png")

    def test_jpeg_image(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Text")
        page.insert_image(pymupdf.Rect(72, 100, 172, 200), stream=create_test_jpeg())
        doc.save(pdf_path)
        doc.close()

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(include_images=True)
        check_image_embedded(sections[0].content)
        mime = get_first_image_mime_type(sections[0].content)
        assert mime in ("image/png", "image/jpeg")

    def test_images_across_pages(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        for i, color in enumerate(["red", "blue", "green"]):
            page = doc.new_page()
            page.insert_text((72, 72), f"Page{i+1}Text")
            page.insert_image(pymupdf.Rect(72, 120, 172, 220), stream=create_test_png(color=color))
        doc.save(pdf_path)
        doc.close()

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(include_images=True)
        assert count_image_blocks(sections[0].content) == 3


class TestPdfDpi:
    def test_different_dpi_produces_different_sizes(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Text")
        page.insert_image(pymupdf.Rect(72, 120, 272, 320), stream=create_test_png())
        doc.save(pdf_path)
        doc.close()

        ext = PdfExtractor(str(pdf_path))
        low = ext.extract_text_by_sections(include_images=True, image_dpi=72)
        high = ext.extract_text_by_sections(include_images=True, image_dpi=300)

        low_size = next(len(b.image_url) for b in low[0].content if isinstance(b, ImageBlock))
        high_size = next(len(b.image_url) for b in high[0].content if isinstance(b, ImageBlock))
        assert high_size > low_size


class TestPdfTocEdgeCases:
    def test_max_depth_filters_sections(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        for title, size, content in [
            ("Chapter 1", 16, "Content of Chapter 1."),
            ("Section 1.1", 14, "Content of Section 1.1."),
            ("Subsection 1.1.1", 12, "Content of Subsection 1.1.1."),
            ("Chapter 2", 16, "Content of Chapter 2."),
        ]:
            page = doc.new_page()
            page.insert_text((72, 50), title, fontsize=size)
            page.insert_text((72, 80), content)
        doc.set_toc([
            (1, "Chapter 1", 1), (2, "Section 1.1", 2),
            (3, "Subsection 1.1.1", 3), (1, "Chapter 2", 4),
        ])
        doc.save(pdf_path)
        doc.close()

        ext = PdfExtractor(str(pdf_path))
        assert len(ext.extract_text_by_sections(max_depth=1)) == 2
        assert len(ext.extract_text_by_sections(max_depth=2)) == 3
        assert len(ext.extract_text_by_sections(max_depth=3)) == 4

    def test_deep_nesting_5_levels(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        levels = [(1, "Level 1"), (2, "Level 2"), (3, "Level 3"), (4, "Level 4"), (5, "Level 5")]
        toc = []
        for i, (level, title) in enumerate(levels):
            page = doc.new_page()
            page.insert_text((72, 50), title, fontsize=18 - level * 2)
            page.insert_text((72, 80), f"Content of {title}.")
            toc.append((level, title, i + 1))
        doc.set_toc(toc)
        doc.save(pdf_path)
        doc.close()

        ext = PdfExtractor(str(pdf_path))
        assert len(ext.extract_text_by_sections(max_depth=2)) == 2
        assert len(ext.extract_text_by_sections(max_depth=5)) == 5


class TestPdfParameterCombinations:
    def test_max_depth_with_include_images_false(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page1 = doc.new_page()
        page1.insert_text((72, 50), "Chapter 1", fontsize=16)
        page1.insert_text((72, 80), "Content of Chapter 1.")
        page1.insert_image(pymupdf.Rect(72, 120, 172, 220), stream=create_test_png())
        page2 = doc.new_page()
        page2.insert_text((72, 50), "Chapter 2", fontsize=16)
        page2.insert_text((72, 80), "Content of Chapter 2.")
        doc.set_toc([(1, "Chapter 1", 1), (1, "Chapter 2", 2)])
        doc.save(pdf_path)
        doc.close()

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(max_depth=1, include_images=False)
        assert len(sections) == 2
        for s in sections:
            check_image_not_embedded(s.content)

    def test_all_parameters_combined(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Some text")
        page.insert_image(pymupdf.Rect(72, 120, 172, 220), stream=create_test_png())
        doc.save(pdf_path)
        doc.close()

        sections = PdfExtractor(str(pdf_path)).extract_text_by_sections(max_depth=0, include_images=True, image_dpi=72)
        assert len(sections) >= 1
        check_image_embedded(sections[0].content)


class TestPdfMetadata:
    def test_extracts_title_and_author(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Content")
        doc.set_metadata({"title": "Test Title", "author": "Test Author"})
        doc.save(pdf_path)
        doc.close()

        check_metadata(PdfExtractor(str(pdf_path)), "Test Title", "Test Author")

    def test_missing_metadata(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Content")
        doc.save(pdf_path)
        doc.close()

        check_metadata(PdfExtractor(str(pdf_path)), None, None)


class TestPdfErrorHandling:
    def test_corrupt_file(self, tmp_path):
        pdf_path = tmp_path / "corrupt.pdf"
        pdf_path.write_bytes(b"not a valid pdf")
        with pytest.raises(Exception):
            PdfExtractor(str(pdf_path)).extract_text_by_sections()

    def test_empty_file(self, tmp_path):
        pdf_path = tmp_path / "empty.pdf"
        pdf_path.write_bytes(b"")
        with pytest.raises(Exception):
            PdfExtractor(str(pdf_path)).extract_text_by_sections()

    def test_nonexistent_file(self, tmp_path):
        with pytest.raises(Exception):
            PdfExtractor(str(tmp_path / "nope.pdf")).extract_text_by_sections()
