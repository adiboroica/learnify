"""Unit tests for the extractor registry and factory."""

import pytest

from tools.file_processor import (
    SUPPORTED_FILE_TYPES,
    get_extractor,
    get_supported_extensions,
    is_supported,
)
from tools.file_processor.decorators import (
    register_extractor,
    is_registered_extractor,
    get_registered_extension,
)
from tools.file_processor.strategies.markdown import MarkdownExtractor


class TestExtractorFactory:
    def test_returns_markdown_extractor_for_md(self):
        extractor = get_extractor("test.md")
        assert isinstance(extractor, MarkdownExtractor)

    def test_raises_for_unsupported_type(self):
        with pytest.raises(ValueError, match="Unsupported file type"):
            get_extractor("test.txt")

    def test_supported_file_types_constant(self):
        assert ".pdf" in SUPPORTED_FILE_TYPES
        assert ".epub" in SUPPORTED_FILE_TYPES
        assert ".mobi" in SUPPORTED_FILE_TYPES
        assert ".md" in SUPPORTED_FILE_TYPES

    def test_is_supported_valid(self):
        assert is_supported("document.pdf") is True
        assert is_supported("book.epub") is True
        assert is_supported("book.mobi") is True
        assert is_supported("readme.md") is True

    def test_is_supported_invalid(self):
        assert is_supported("document.txt") is False
        assert is_supported("image.png") is False
        assert is_supported("data.json") is False

    def test_get_supported_extensions_sorted(self):
        extensions = get_supported_extensions()
        assert isinstance(extensions, list)
        assert extensions == sorted(extensions)
        assert len(extensions) == 4


class TestDecoratorPattern:
    def test_register_extractor_marks_class(self):
        @register_extractor(".testfoo")
        class TestExtractor:
            def __init__(self, file_path: str):
                self.file_path = file_path

        assert is_registered_extractor(TestExtractor) is True
        assert get_registered_extension(TestExtractor) == ".testfoo"

    def test_undecorated_class_not_registered(self):
        class PlainClass:
            pass

        assert is_registered_extractor(PlainClass) is False


class TestExtensionHandling:
    def test_case_insensitive(self):
        assert is_supported("document.PDF") is True
        assert is_supported("book.EPUB") is True
        assert is_supported("readme.MD") is True
        assert is_supported("document.Pdf") is True

    def test_uppercase_returns_correct_extractor(self):
        extractor = get_extractor("test.MD")
        assert isinstance(extractor, MarkdownExtractor)

    def test_multiple_dots_in_path(self):
        assert is_supported("file.backup.pdf") is True
        assert is_supported("my.book.v2.epub") is True

    def test_no_extension(self):
        assert is_supported("noextension") is False
        assert is_supported("README") is False

    def test_empty_filename(self):
        assert is_supported("") is False

    def test_full_path_extracts_extension(self):
        assert is_supported("/path/to/document.pdf") is True
        assert is_supported("./relative/path/file.md") is True
