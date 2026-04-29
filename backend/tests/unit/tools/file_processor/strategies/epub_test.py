"""Unit tests for the EPUB extractor strategy."""

from pathlib import Path

import pytest
from ebooklib import epub

from tools.file_processor.strategies.epub import EpubExtractor, EpubContentParser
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
    check_content_order,
    check_metadata,
    create_test_png,
    create_test_jpeg,
    count_image_blocks,
)


def create_epub_with_toc(path: Path) -> None:
    book = epub.EpubBook()
    book.set_identifier("test123")
    book.set_title("Test Book")
    book.add_author("Test Author")

    ch1 = epub.EpubHtml(title=TITLE_CH1, file_name="ch1.xhtml",
                         content=f"<h1>{TITLE_CH1}</h1><p>{CONTENT_CH1}</p>")
    s11 = epub.EpubHtml(title=TITLE_CH1_1, file_name="s11.xhtml",
                         content=f"<h2>{TITLE_CH1_1}</h2><p>{CONTENT_CH1_1}</p>")
    ss111 = epub.EpubHtml(title=TITLE_CH1_1_1, file_name="ss111.xhtml",
                           content=f"<h3>{TITLE_CH1_1_1}</h3><p>{CONTENT_CH1_1_1}</p>")
    ch2 = epub.EpubHtml(title=TITLE_CH2, file_name="ch2.xhtml",
                         content=f"<h1>{TITLE_CH2}</h1><p>{CONTENT_CH2}</p>")
    s21 = epub.EpubHtml(title=TITLE_CH2_1, file_name="s21.xhtml",
                         content=f"<h2>{TITLE_CH2_1}</h2><p>{CONTENT_CH2_1}</p>")

    for item in (ch1, s11, ss111, ch2, s21):
        book.add_item(item)

    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", ch1, s11, ss111, ch2, s21]
    book.toc = [
        (epub.Link("ch1.xhtml", TITLE_CH1, "ch1"), [
            (epub.Link("s11.xhtml", TITLE_CH1_1, "s11"), [
                epub.Link("ss111.xhtml", TITLE_CH1_1_1, "ss111")
            ])
        ]),
        (epub.Link("ch2.xhtml", TITLE_CH2, "ch2"), [
            epub.Link("s21.xhtml", TITLE_CH2_1, "s21")
        ]),
    ]

    epub.write_epub(path, book)


def create_epub_without_toc(path: Path) -> None:
    book = epub.EpubBook()
    book.set_identifier("test123")
    book.set_title("Test Book")
    book.add_author("Test Author")

    items = []
    for content in [CONTENT_CH1, CONTENT_CH1_1, CONTENT_CH1_1_1, CONTENT_CH2, CONTENT_CH2_1]:
        ch = epub.EpubHtml(title="", file_name=f"ch{len(items)}.xhtml",
                           content=f"<p>{content}</p>")
        book.add_item(ch)
        items.append(ch)

    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav"] + items
    epub.write_epub(path, book)


class TestEpubSectionExtraction:
    def test_negative_depth_raises(self, tmp_path):
        epub_path = tmp_path / "test.epub"
        create_epub_with_toc(epub_path)
        check_extract_with_negative_depth(EpubExtractor(str(epub_path)))

    def test_no_toc_returns_full_document(self, tmp_path):
        epub_path = tmp_path / "test.epub"
        create_epub_without_toc(epub_path)
        check_extract_with_no_section(EpubExtractor(str(epub_path)))

    def test_depth_0_returns_full_document(self, tmp_path):
        epub_path = tmp_path / "test.epub"
        create_epub_with_toc(epub_path)
        check_extract_with_depth_0(EpubExtractor(str(epub_path)))

    def test_depths_1_2_3(self, tmp_path):
        epub_path = tmp_path / "test.epub"
        create_epub_with_toc(epub_path)
        check_extract_with_given_depths(EpubExtractor(str(epub_path)))


class TestEpubMetadata:
    def test_extracts_title_and_author(self, tmp_path):
        epub_path = tmp_path / "test.epub"

        book = epub.EpubBook()
        book.set_identifier("test123")
        book.set_title("Test Title")
        book.add_author("Test Author")
        ch = epub.EpubHtml(title="Ch", file_name="ch.xhtml", content="<p>Content</p>")
        book.add_item(ch)
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav", ch]
        epub.write_epub(epub_path, book)

        check_metadata(EpubExtractor(str(epub_path)), "Test Title", "Test Author")

    def test_missing_metadata(self, tmp_path):
        epub_path = tmp_path / "test.epub"

        book = epub.EpubBook()
        book.set_identifier("test123")
        ch = epub.EpubHtml(title="Ch", file_name="ch.xhtml", content="<p>Content</p>")
        book.add_item(ch)
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav", ch]
        epub.write_epub(epub_path, book)

        check_metadata(EpubExtractor(str(epub_path)), None, None)


class TestEpubImageExtraction:
    def _create_epub_with_image(self, path, img_data, img_name, mime, html_content):
        book = epub.EpubBook()
        book.set_identifier("test123")
        book.set_title("Test Book")

        img_item = epub.EpubImage()
        img_item.file_name = f"images/{img_name}"
        img_item.media_type = mime
        img_item.content = img_data
        book.add_item(img_item)

        ch = epub.EpubHtml(title="Ch1", file_name="ch1.xhtml", content=html_content)
        book.add_item(ch)
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav", ch]
        epub.write_epub(path, book)

    def test_image_embedded(self, tmp_path):
        epub_path = tmp_path / "test.epub"
        self._create_epub_with_image(
            epub_path, create_test_png(), "test.png", "image/png",
            '<h1>Ch1</h1><p>Text</p><img src="images/test.png"/>')

        sections = EpubExtractor(str(epub_path)).extract_text_by_sections(include_images=True)
        check_image_embedded(sections[0].content)

    def test_include_images_false(self, tmp_path):
        epub_path = tmp_path / "test.epub"
        self._create_epub_with_image(
            epub_path, create_test_png(), "test.png", "image/png",
            '<h1>Ch1</h1><img src="images/test.png"/>')

        sections = EpubExtractor(str(epub_path)).extract_text_by_sections(include_images=False)
        check_image_not_embedded(sections[0].content)

    def test_content_order(self, tmp_path):
        epub_path = tmp_path / "test.epub"
        self._create_epub_with_image(
            epub_path, create_test_png(), "test.png", "image/png",
            '<h1>Ch1</h1><p>BeforeImage</p><img src="images/test.png"/><p>AfterImage</p>')

        sections = EpubExtractor(str(epub_path)).extract_text_by_sections(include_images=True)
        check_content_order(sections[0].content, ["BeforeImage", "IMAGE", "AfterImage"])

    def test_png_mime_type(self, tmp_path):
        epub_path = tmp_path / "test.epub"
        self._create_epub_with_image(
            epub_path, create_test_png(), "test.png", "image/png",
            '<h1>Ch1</h1><img src="images/test.png"/>')

        sections = EpubExtractor(str(epub_path)).extract_text_by_sections(include_images=True)
        check_image_mime_type(sections[0].content, "image/png")

    def test_jpeg_mime_type(self, tmp_path):
        epub_path = tmp_path / "test.epub"
        self._create_epub_with_image(
            epub_path, create_test_jpeg(), "test.jpg", "image/jpeg",
            '<h1>Ch1</h1><img src="images/test.jpg"/>')

        sections = EpubExtractor(str(epub_path)).extract_text_by_sections(include_images=True)
        check_image_mime_type(sections[0].content, "image/jpeg")

    def test_multiple_images(self, tmp_path):
        epub_path = tmp_path / "test.epub"

        book = epub.EpubBook()
        book.set_identifier("test123")
        book.set_title("Test Book")

        for name, color in [("first.png", "red"), ("second.png", "blue")]:
            img = epub.EpubImage()
            img.file_name = f"images/{name}"
            img.media_type = "image/png"
            img.content = create_test_png(color=color)
            book.add_item(img)

        ch = epub.EpubHtml(title="Ch1", file_name="ch1.xhtml",
                           content='<h1>Ch1</h1><p>First</p><img src="images/first.png"/><p>Second</p><img src="images/second.png"/><p>Third</p>')
        book.add_item(ch)
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav", ch]
        epub.write_epub(epub_path, book)

        sections = EpubExtractor(str(epub_path)).extract_text_by_sections(include_images=True)
        assert count_image_blocks(sections[0].content) == 2
        check_content_order(sections[0].content, ["First", "IMAGE", "Second", "IMAGE", "Third"])


class TestEpubImagePathNormalization:
    def test_exact_match(self):
        parser = EpubContentParser({"images/test.png": "data:image/png;base64,abc"})
        assert parser._find_image("images/test.png") == "data:image/png;base64,abc"

    def test_filename_only(self):
        parser = EpubContentParser({"test.png": "data:image/png;base64,abc"})
        assert parser._find_image("some/path/test.png") == "data:image/png;base64,abc"

    def test_leading_dotdot_removal(self):
        parser = EpubContentParser({"images/test.png": "data:image/png;base64,abc"})
        assert parser._find_image("../images/test.png") == "data:image/png;base64,abc"

    def test_multiple_dotdot_removal(self):
        parser = EpubContentParser({"images/test.png": "data:image/png;base64,abc"})
        assert parser._find_image("../../images/test.png") == "data:image/png;base64,abc"

    def test_partial_path_match(self):
        parser = EpubContentParser({"OEBPS/images/test.png": "data:image/png;base64,abc"})
        assert parser._find_image("images/test.png") == "data:image/png;base64,abc"

    def test_key_ends_with_filename(self):
        parser = EpubContentParser({"content/images/test.png": "data:image/png;base64,abc"})
        assert parser._find_image("test.png") == "data:image/png;base64,abc"

    def test_src_ends_with_key(self):
        parser = EpubContentParser({"test.png": "data:image/png;base64,abc"})
        assert parser._find_image("chapter1/images/test.png") == "data:image/png;base64,abc"

    def test_key_ends_with_src(self):
        parser = EpubContentParser({"OEBPS/chapter1/images/photo.jpg": "data:image/jpeg;base64,xyz"})
        assert parser._find_image("chapter1/images/photo.jpg") == "data:image/jpeg;base64,xyz"

    def test_oebps_prefix_match(self):
        parser = EpubContentParser({
            "OEBPS/images/cover.jpg": "data:image/jpeg;base64,cover",
            "images/cover.jpg": "data:image/jpeg;base64,cover",
            "cover.jpg": "data:image/jpeg;base64,cover",
        })
        assert parser._find_image("OEBPS/images/cover.jpg") is not None
        assert parser._find_image("images/cover.jpg") is not None
        assert parser._find_image("../images/cover.jpg") is not None
        assert parser._find_image("cover.jpg") is not None

    def test_deeply_nested_path(self):
        parser = EpubContentParser({"a/b/c/d/image.png": "data:image/png;base64,nested"})
        assert parser._find_image("c/d/image.png") is not None
        assert parser._find_image("d/image.png") is not None
        assert parser._find_image("image.png") is not None

    def test_empty_src(self):
        parser = EpubContentParser({"test.png": "data:image/png;base64,abc"})
        assert parser._find_image("") is None

    def test_not_found(self):
        parser = EpubContentParser({"other.png": "data:image/png;base64,abc"})
        assert parser._find_image("notexist.png") is None


class TestEpubErrorHandling:
    def test_corrupt_file(self, tmp_path):
        epub_path = tmp_path / "corrupt.epub"
        epub_path.write_bytes(b"not a valid epub")
        with pytest.raises(Exception):
            EpubExtractor(str(epub_path)).extract_text_by_sections()

    def test_empty_file(self, tmp_path):
        epub_path = tmp_path / "empty.epub"
        epub_path.write_bytes(b"")
        with pytest.raises(Exception):
            EpubExtractor(str(epub_path)).extract_text_by_sections()

    def test_nonexistent_file(self, tmp_path):
        with pytest.raises(Exception):
            EpubExtractor(str(tmp_path / "nope.epub")).extract_text_by_sections()
