"""Unit tests for the Markdown extractor strategy."""

import os
import pytest
import tempfile

from tools.file_processor.strategies.markdown import MarkdownExtractor
from tests.unit.tools.file_processor.strategies._shared import (
    TITLE_CH1, CONTENT_CH1,
    TITLE_CH1_1, CONTENT_CH1_1,
    TITLE_CH1_1_1, CONTENT_CH1_1_1,
    TITLE_CH2, CONTENT_CH2,
    TITLE_CH2_1, CONTENT_CH2_1,
    check_extract_with_negative_depth,
    check_extract_with_depth_0,
    check_extract_with_given_depths,
    check_image_embedded,
    check_image_not_embedded,
    check_image_mime_type,
    check_metadata,
    create_test_png,
    create_test_jpeg,
    get_text_from_blocks,
    has_image_block,
)

# Standard test markdown with 3 levels of headings
STANDARD_MD = f"""# {TITLE_CH1}

{CONTENT_CH1}

## {TITLE_CH1_1}

{CONTENT_CH1_1}

### {TITLE_CH1_1_1}

{CONTENT_CH1_1_1}

# {TITLE_CH2}

{CONTENT_CH2}

## {TITLE_CH2_1}

{CONTENT_CH2_1}
"""


@pytest.fixture
def md_file(tmp_path):
    """Create a standard markdown test file."""
    filepath = tmp_path / "test.md"
    filepath.write_text(STANDARD_MD, encoding="utf-8")
    return str(filepath)


@pytest.fixture
def extractor(md_file):
    return MarkdownExtractor(md_file)


class TestSectionExtraction:
    def test_depth_0_returns_full_document(self, extractor):
        check_extract_with_depth_0(extractor)

    def test_depths_1_2_3(self, extractor):
        check_extract_with_given_depths(extractor)

    def test_negative_depth_raises(self, extractor):
        check_extract_with_negative_depth(extractor)

    def test_empty_file(self, tmp_path):
        filepath = tmp_path / "empty.md"
        filepath.write_text("", encoding="utf-8")
        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        assert len(sections) == 1
        assert sections[0].content == []

    def test_no_headings_returns_full_document(self, tmp_path):
        filepath = tmp_path / "noheadings.md"
        filepath.write_text("Just some plain text.", encoding="utf-8")
        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=1)
        assert len(sections) == 1
        assert "Just some plain text." in get_text_from_blocks(sections[0].content)


class TestMetadata:
    def test_frontmatter_extraction(self, tmp_path):
        content = '---\ntitle: "My Book"\nauthor: "Jane Doe"\n---\n\n# Chapter 1\n\nContent.'
        filepath = tmp_path / "meta.md"
        filepath.write_text(content, encoding="utf-8")
        ext = MarkdownExtractor(str(filepath))
        check_metadata(ext, "My Book", "Jane Doe")

    def test_no_frontmatter(self, extractor):
        check_metadata(extractor, None, None)


class TestImageHandling:
    def test_local_image_embedded(self, tmp_path):
        img_data = create_test_png()
        img_path = tmp_path / "image.png"
        img_path.write_bytes(img_data)

        md_content = f"# Title\n\nSome text.\n\n![Alt]({img_path.name})\n\nMore text."
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        check_image_embedded(sections[0].content)
        check_image_mime_type(sections[0].content, "image/png")

    def test_jpeg_mime_type(self, tmp_path):
        img_data = create_test_jpeg()
        img_path = tmp_path / "photo.jpg"
        img_path.write_bytes(img_data)

        md_content = f"# Title\n\n![Photo]({img_path.name})\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        check_image_mime_type(sections[0].content, "image/jpeg")

    def test_missing_image_preserved_as_text(self, tmp_path):
        md_content = "# Title\n\n![Alt](nonexistent.png)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        # Missing image should be kept as markdown text
        assert not has_image_block(sections[0].content)
        text = get_text_from_blocks(sections[0].content)
        assert "![Alt](nonexistent.png)" in text

    def test_include_images_false(self, tmp_path):
        img_data = create_test_png()
        img_path = tmp_path / "image.png"
        img_path.write_bytes(img_data)

        md_content = f"# Title\n\nText before.\n\n![Alt]({img_path.name})\n\nText after."
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0, include_images=False)
        check_image_not_embedded(sections[0].content)

    def test_text_only_document(self, tmp_path):
        md_content = "# Title\n\nJust text, no images at all."
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        assert not has_image_block(sections[0].content)
        assert "Just text" in get_text_from_blocks(sections[0].content)


def _make_streaming_response(content: bytes, content_type: str = "image/png"):
    """Build a fake streaming response compatible with the new SSRF-aware loader.

    Acts as a context manager (so `with requests.get(...) as response:` works)
    and provides `iter_content()` for the streamed size cap.
    """

    class FakeResponse:
        headers = {"Content-Type": content_type, "Content-Length": str(len(content))}

        def raise_for_status(self):
            pass

        def iter_content(self, chunk_size: int = 64 * 1024):
            yield content

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    return FakeResponse()


class TestRemoteImages:
    def test_http_url_loaded(self, tmp_path, monkeypatch):
        import requests
        from tools.file_processor.strategies import markdown as md_module

        # Treat example.com as a public host so the SSRF check passes.
        monkeypatch.setattr(md_module, "_is_safe_remote_url", lambda url: True)
        monkeypatch.setattr(
            requests, "get", lambda *a, **kw: _make_streaming_response(create_test_png())
        )

        md_content = "# Title\n\n![Remote](http://example.com/image.png)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        check_image_embedded(sections[0].content)

    def test_https_url_loaded(self, tmp_path, monkeypatch):
        import requests
        from tools.file_processor.strategies import markdown as md_module

        monkeypatch.setattr(md_module, "_is_safe_remote_url", lambda url: True)
        monkeypatch.setattr(
            requests, "get", lambda *a, **kw: _make_streaming_response(create_test_png())
        )

        md_content = "# Title\n\n![Remote](https://example.com/image.png)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        check_image_embedded(sections[0].content)

    # --- H1 SSRF protection ---------------------------------------------------

    def test_remote_image_localhost_rejected(self, tmp_path, monkeypatch):
        """SSRF guard: a URL whose host resolves to loopback must not be fetched."""
        import requests

        called = {"hit": False}

        def fail_if_called(*a, **kw):
            called["hit"] = True
            return _make_streaming_response(create_test_png())

        monkeypatch.setattr(requests, "get", fail_if_called)

        md_content = "# Title\n\n![Local](http://127.0.0.1/foo.png)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        assert not has_image_block(sections[0].content)
        assert not called["hit"], "fetch must not be attempted for loopback URLs"
        assert "![Local]" in get_text_from_blocks(sections[0].content)

    def test_remote_image_metadata_endpoint_rejected(self, tmp_path, monkeypatch):
        """SSRF guard: link-local 169.254.169.254 (cloud metadata) must be blocked."""
        import requests

        called = {"hit": False}

        def fail_if_called(*a, **kw):
            called["hit"] = True
            return _make_streaming_response(create_test_png())

        monkeypatch.setattr(requests, "get", fail_if_called)

        md_content = "# Title\n\n![Meta](http://169.254.169.254/latest/meta-data/)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        assert not has_image_block(sections[0].content)
        assert not called["hit"]

    def test_remote_image_oversized_rejected(self, tmp_path, monkeypatch):
        """Streamed size cap rejects bodies larger than 5 MB."""
        import requests
        from tools.file_processor.strategies import markdown as md_module

        monkeypatch.setattr(md_module, "_is_safe_remote_url", lambda url: True)
        # Pretend the server declares an enormous Content-Length.
        big = b"x" * 100  # actual body small; declared header large
        response = _make_streaming_response(big, content_type="image/png")
        response.headers = {
            "Content-Type": "image/png",
            "Content-Length": str(10 * 1024 * 1024),  # 10 MB > 5 MB cap
        }
        monkeypatch.setattr(requests, "get", lambda *a, **kw: response)

        md_content = "# Title\n\n![Big](https://example.com/big.png)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        assert not has_image_block(sections[0].content)

    def test_remote_image_non_image_content_type_rejected(self, tmp_path, monkeypatch):
        """Content-Type allowlist rejects HTML/plain bodies pretending to be images."""
        import requests
        from tools.file_processor.strategies import markdown as md_module

        monkeypatch.setattr(md_module, "_is_safe_remote_url", lambda url: True)
        monkeypatch.setattr(
            requests,
            "get",
            lambda *a, **kw: _make_streaming_response(b"<html>", content_type="text/html"),
        )

        md_content = "# Title\n\n![Html](https://example.com/index.html)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        assert not has_image_block(sections[0].content)

    def test_invalid_url_preserved_as_text(self, tmp_path, monkeypatch):
        import requests

        def fail_get(*a, **kw):
            raise requests.RequestException("Connection failed")

        monkeypatch.setattr(requests, "get", fail_get)

        md_content = "# Title\n\n![Alt](https://invalid.example.com/nope.png)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        assert not has_image_block(sections[0].content)
        text = get_text_from_blocks(sections[0].content)
        assert "![Alt]" in text

    def test_timeout_preserved_as_text(self, tmp_path, monkeypatch):
        import requests

        def timeout_get(*a, **kw):
            raise requests.Timeout("Timed out")

        monkeypatch.setattr(requests, "get", timeout_get)

        md_content = "# Title\n\n![Alt](https://slow.example.com/img.png)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        assert not has_image_block(sections[0].content)


class TestMarkdownEdgeCases:
    def test_image_with_spaces_in_path(self, tmp_path):
        img_data = create_test_png()
        img_path = tmp_path / "my image.png"
        img_path.write_bytes(img_data)

        md_content = f"# Title\n\n![Alt](my image.png)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        # Space in filename — may or may not resolve depending on regex
        # Just verify it doesn't crash
        assert len(sections) == 1

    def test_absolute_path_rejected(self, tmp_path):
        """H2: absolute paths must NOT load — they escape the upload sandbox."""
        img_data = create_test_png()
        img_path = tmp_path / "absolute.png"
        img_path.write_bytes(img_data)

        md_content = f"# Title\n\n![Alt]({img_path})\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        assert not has_image_block(sections[0].content)
        # Markdown reference is preserved as text so the user notices.
        assert "![Alt]" in get_text_from_blocks(sections[0].content)

    def test_parent_traversal_rejected(self, tmp_path):
        """H2: ../ segments in image paths must NOT load."""
        # Create an image one level above the markdown's directory.
        outer_dir = tmp_path / "outer"
        outer_dir.mkdir()
        img_path = outer_dir / "outside.png"
        img_path.write_bytes(create_test_png())

        md_dir = outer_dir / "inner"
        md_dir.mkdir()
        md_content = "# Title\n\n![Outside](../outside.png)\n"
        filepath = md_dir / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        assert not has_image_block(sections[0].content)

    def test_in_sandbox_image_loads(self, tmp_path):
        """H2 regression guard: a normal sibling-of-md image still works."""
        img_path = tmp_path / "neighbor.png"
        img_path.write_bytes(create_test_png())

        md_content = "# Title\n\n![Alt](neighbor.png)\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        check_image_embedded(sections[0].content)

    def test_section_split_preserves_images(self, tmp_path):
        """H4: when max_depth>0, ImageBlocks must survive into the right section."""
        img_path = tmp_path / "ch1.png"
        img_path.write_bytes(create_test_png())

        md_content = (
            "# Chapter 1\n\n"
            "Intro text.\n\n"
            "![Ch1 image](ch1.png)\n\n"
            "More chapter 1 text.\n\n"
            "# Chapter 2\n\n"
            "Chapter 2 text only.\n"
        )
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=1, include_images=True)

        assert len(sections) == 2
        # Chapter 1 has an image; Chapter 2 has none.
        assert has_image_block(sections[0].content), \
            "Chapter 1 must keep its embedded image"
        assert not has_image_block(sections[1].content), \
            "Chapter 2 has no images and must not pick one up"

    def test_unsupported_image_format_keeps_reference(self, tmp_path):
        # Create a file that's not an image
        fake_path = tmp_path / "data.svg"
        fake_path.write_text("<svg></svg>", encoding="utf-8")

        md_content = f"# Title\n\n![Alt]({fake_path.name})\n"
        filepath = tmp_path / "test.md"
        filepath.write_text(md_content, encoding="utf-8")

        ext = MarkdownExtractor(str(filepath))
        sections = ext.extract_text_by_sections(max_depth=0)
        # SVG might or might not be detected — just ensure no crash
        assert len(sections) == 1


class TestErrorHandling:
    def test_nonexistent_file_raises(self):
        ext = MarkdownExtractor("/nonexistent/file.md")
        with pytest.raises(FileNotFoundError):
            ext.extract_text_by_sections()

    def test_nonexistent_file_metadata_raises(self):
        ext = MarkdownExtractor("/nonexistent/file.md")
        with pytest.raises(FileNotFoundError):
            ext.get_metadata()
