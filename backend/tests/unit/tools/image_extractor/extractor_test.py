"""Unit tests for the image extractor."""

import base64
import io
from types import SimpleNamespace
import zipfile
from pathlib import Path

import pytest
import pymupdf
from ebooklib import epub
from PIL import Image

from tools.image_extractor import extract_images
from tools.image_extractor import extractor as image_extractor_module


def _create_test_png(width=100, height=100, color="red") -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _create_test_jpeg(width=100, height=100, color="blue") -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _read_zip(data: bytes) -> zipfile.ZipFile:
    return zipfile.ZipFile(io.BytesIO(data), "r")


# ============================================================================
# PDF Tests
# ============================================================================


class TestPdfImageExtraction:
    def test_single_image(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_image(pymupdf.Rect(72, 72, 172, 172), stream=_create_test_png())
        doc.save(pdf_path)
        doc.close()

        result = extract_images(str(pdf_path))
        zf = _read_zip(result)
        assert len(zf.namelist()) == 1
        assert zf.namelist()[0] == "1.png"

    def test_multiple_images(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        for color in ["red", "blue", "green"]:
            page.insert_image(
                pymupdf.Rect(72, 72, 172, 172), stream=_create_test_png(color=color)
            )
        doc.save(pdf_path)
        doc.close()

        result = extract_images(str(pdf_path))
        zf = _read_zip(result)
        assert len(zf.namelist()) == 3

    def test_images_across_pages(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        for color in ["red", "blue"]:
            page = doc.new_page()
            page.insert_image(
                pymupdf.Rect(72, 72, 172, 172), stream=_create_test_png(color=color)
            )
        doc.save(pdf_path)
        doc.close()

        result = extract_images(str(pdf_path))
        zf = _read_zip(result)
        assert len(zf.namelist()) == 2

    def test_no_images(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Text only, no images")
        doc.save(pdf_path)
        doc.close()

        result = extract_images(str(pdf_path))
        zf = _read_zip(result)
        assert len(zf.namelist()) == 0

    def test_preserves_image_format(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_image(pymupdf.Rect(72, 72, 172, 172), stream=_create_test_png())
        doc.save(pdf_path)
        doc.close()

        result = extract_images(str(pdf_path))
        zf = _read_zip(result)
        # PNG inserted, should come out as png
        assert zf.namelist()[0].endswith(".png")

    def test_valid_zip(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_image(pymupdf.Rect(72, 72, 172, 172), stream=_create_test_png())
        doc.save(pdf_path)
        doc.close()

        result = extract_images(str(pdf_path))
        assert zipfile.is_zipfile(io.BytesIO(result))


# ============================================================================
# EPUB Tests
# ============================================================================


class TestEpubImageExtraction:
    def test_single_image(self, tmp_path):
        epub_path = tmp_path / "test.epub"

        book = epub.EpubBook()
        book.set_identifier("test123")
        book.set_title("Test")

        img = epub.EpubImage()
        img.file_name = "images/test.png"
        img.media_type = "image/png"
        img.content = _create_test_png()
        book.add_item(img)

        ch = epub.EpubHtml(title="Ch", file_name="ch.xhtml", content="<p>Text</p>")
        book.add_item(ch)
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav", ch]
        epub.write_epub(epub_path, book)

        result = extract_images(str(epub_path))
        zf = _read_zip(result)
        assert len(zf.namelist()) == 1
        assert zf.namelist()[0] == "1.png"

    def test_multiple_images(self, tmp_path):
        epub_path = tmp_path / "test.epub"

        book = epub.EpubBook()
        book.set_identifier("test123")
        book.set_title("Test")

        for i, (name, mime) in enumerate([
            ("img1.png", "image/png"),
            ("img2.jpg", "image/jpeg"),
            ("img3.png", "image/png"),
        ]):
            img = epub.EpubImage()
            img.file_name = f"images/{name}"
            img.media_type = mime
            img.content = _create_test_png() if "png" in name else _create_test_jpeg()
            book.add_item(img)

        ch = epub.EpubHtml(title="Ch", file_name="ch.xhtml", content="<p>Text</p>")
        book.add_item(ch)
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav", ch]
        epub.write_epub(epub_path, book)

        result = extract_images(str(epub_path))
        zf = _read_zip(result)
        assert len(zf.namelist()) == 3

    def test_preserves_mime_types(self, tmp_path):
        epub_path = tmp_path / "test.epub"

        book = epub.EpubBook()
        book.set_identifier("test123")
        book.set_title("Test")

        png_img = epub.EpubImage()
        png_img.file_name = "images/pic.png"
        png_img.media_type = "image/png"
        png_img.content = _create_test_png()
        book.add_item(png_img)

        jpg_img = epub.EpubImage()
        jpg_img.file_name = "images/photo.jpg"
        jpg_img.media_type = "image/jpeg"
        jpg_img.content = _create_test_jpeg()
        book.add_item(jpg_img)

        ch = epub.EpubHtml(title="Ch", file_name="ch.xhtml", content="<p>Text</p>")
        book.add_item(ch)
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav", ch]
        epub.write_epub(epub_path, book)

        result = extract_images(str(epub_path))
        zf = _read_zip(result)
        names = zf.namelist()
        extensions = {n.split(".")[-1] for n in names}
        assert "png" in extensions
        assert "jpg" in extensions

    def test_no_images(self, tmp_path):
        epub_path = tmp_path / "test.epub"

        book = epub.EpubBook()
        book.set_identifier("test123")
        book.set_title("Test")
        ch = epub.EpubHtml(title="Ch", file_name="ch.xhtml", content="<p>Text only</p>")
        book.add_item(ch)
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        book.spine = ["nav", ch]
        epub.write_epub(epub_path, book)

        result = extract_images(str(epub_path))
        zf = _read_zip(result)
        assert len(zf.namelist()) == 0


# ============================================================================
# MOBI Tests
# ============================================================================


class TestMobiImageExtraction:
    def _save_as_mobi(self, doc, path):
        pdf_path = path.with_suffix(".pdf")
        doc.save(pdf_path)
        doc.close()
        pdf_path.rename(path)

    def test_single_image(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_image(pymupdf.Rect(72, 72, 172, 172), stream=_create_test_png())
        self._save_as_mobi(doc, mobi_path)

        result = extract_images(str(mobi_path))
        zf = _read_zip(result)
        assert len(zf.namelist()) == 1

    def test_no_images(self, tmp_path):
        mobi_path = tmp_path / "test.mobi"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Text only")
        self._save_as_mobi(doc, mobi_path)

        result = extract_images(str(mobi_path))
        zf = _read_zip(result)
        assert len(zf.namelist()) == 0

    def test_uses_markdown_embedded_images_when_low_level_list_is_empty(
        self, tmp_path, monkeypatch
    ):
        png_bytes = _create_test_png()
        encoded = base64.b64encode(png_bytes).decode("utf-8")
        mobi_path = tmp_path / "book.mobi"
        mobi_path.write_bytes(b"synthetic mobi")

        class FakePage:
            def get_images(self, full=True):
                return []

        class FakeDoc:
            name = str(mobi_path)
            closed = False

            def __len__(self):
                return 1

            def __getitem__(self, index):
                return FakePage()

            def close(self):
                self.closed = True

        fake_doc = FakeDoc()

        def fake_to_markdown(doc, **kwargs):
            assert kwargs["embed_images"] is True
            return f"Text\n\n![cover](data:image/png;base64,{encoded})\n"

        monkeypatch.setattr(image_extractor_module.pymupdf, "open", lambda _: fake_doc)
        monkeypatch.setattr(
            image_extractor_module,
            "pymupdf4llm",
            SimpleNamespace(to_markdown=fake_to_markdown),
            raising=False,
        )

        result = extract_images(str(mobi_path))
        zf = _read_zip(result)

        assert zf.namelist() == ["1.png"]
        assert zf.read("1.png") == png_bytes
        assert fake_doc.closed is True


# ============================================================================
# Naming / ZIP Structure Tests
# ============================================================================


class TestZipNaming:
    def test_single_image_no_padding(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_image(pymupdf.Rect(72, 72, 172, 172), stream=_create_test_png())
        doc.save(pdf_path)
        doc.close()

        result = extract_images(str(pdf_path))
        zf = _read_zip(result)
        assert zf.namelist() == ["1.png"]

    def test_two_digit_padding(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        for _ in range(12):
            page = doc.new_page()
            page.insert_image(
                pymupdf.Rect(72, 72, 172, 172), stream=_create_test_png()
            )
        doc.save(pdf_path)
        doc.close()

        result = extract_images(str(pdf_path))
        zf = _read_zip(result)
        names = zf.namelist()
        assert len(names) == 12
        assert names[0] == "01.png"
        assert names[8] == "09.png"
        assert names[11] == "12.png"

    def test_sequential_ordering(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        for _ in range(5):
            page = doc.new_page()
            page.insert_image(
                pymupdf.Rect(72, 72, 172, 172), stream=_create_test_png()
            )
        doc.save(pdf_path)
        doc.close()

        result = extract_images(str(pdf_path))
        zf = _read_zip(result)
        names = zf.namelist()
        assert names == ["1.png", "2.png", "3.png", "4.png", "5.png"]

    def test_empty_zip(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "No images")
        doc.save(pdf_path)
        doc.close()

        result = extract_images(str(pdf_path))
        zf = _read_zip(result)
        assert len(zf.namelist()) == 0
        assert zipfile.is_zipfile(io.BytesIO(result))

    def test_zip_bytes_are_deterministic(self, tmp_path, monkeypatch):
        pdf_path = tmp_path / "test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_image(pymupdf.Rect(72, 72, 172, 172), stream=_create_test_png())
        doc.save(pdf_path)
        doc.close()

        monkeypatch.setattr(zipfile.time, "time", lambda: 1_700_000_000)
        first = extract_images(str(pdf_path))

        monkeypatch.setattr(zipfile.time, "time", lambda: 1_700_000_010)
        second = extract_images(str(pdf_path))

        assert first == second


# ============================================================================
# Error Handling
# ============================================================================


class TestErrorHandling:
    def test_unsupported_format(self, tmp_path):
        md_path = tmp_path / "test.md"
        md_path.write_text("# Hello")
        with pytest.raises(ValueError, match="Unsupported file type"):
            extract_images(str(md_path))

    def test_corrupt_pdf(self, tmp_path):
        path = tmp_path / "corrupt.pdf"
        path.write_bytes(b"not a valid pdf")
        with pytest.raises(Exception):
            extract_images(str(path))

    def test_corrupt_epub(self, tmp_path):
        path = tmp_path / "corrupt.epub"
        path.write_bytes(b"not a valid epub")
        with pytest.raises(Exception):
            extract_images(str(path))

    def test_empty_file(self, tmp_path):
        path = tmp_path / "empty.pdf"
        path.write_bytes(b"")
        with pytest.raises(Exception):
            extract_images(str(path))

    def test_nonexistent_file(self, tmp_path):
        with pytest.raises(Exception):
            extract_images(str(tmp_path / "nope.pdf"))
