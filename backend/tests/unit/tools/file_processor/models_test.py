"""Unit tests for file processor data models."""

import pytest

from tools.file_processor.models import FileSection, TextBlock, ImageBlock, Metadata


class TestFileSection:
    def test_create_with_all_fields(self):
        content = [TextBlock(text="Content")]
        section = FileSection(level=1, title="Test", content=content)
        assert section.level == 1
        assert section.title == "Test"
        assert section.content == content

    def test_equality(self):
        content = [TextBlock(text="Content")]
        section1 = FileSection(level=1, title="Test", content=content)
        section2 = FileSection(level=1, title="Test", content=content)
        assert section1 == section2

    def test_negative_level_raises(self):
        with pytest.raises(ValueError, match="level must be a non-negative integer"):
            FileSection(level=-1, title="Test", content=[TextBlock(text="Content")])

    def test_level_zero_allowed(self):
        section = FileSection(level=0, title="Document", content=[])
        assert section.level == 0


class TestTextBlock:
    def test_create(self):
        block = TextBlock(text="Hello World")
        assert block.text == "Hello World"

    def test_equality(self):
        assert TextBlock(text="a") == TextBlock(text="a")
        assert TextBlock(text="a") != TextBlock(text="b")


class TestImageBlock:
    def test_create(self):
        block = ImageBlock(image_url="data:image/png;base64,abc123")
        assert block.image_url == "data:image/png;base64,abc123"

    def test_equality(self):
        url = "data:image/png;base64,abc"
        assert ImageBlock(image_url=url) == ImageBlock(image_url=url)


class TestMetadata:
    def test_create_with_values(self):
        m = Metadata(title="Title", author="Author")
        assert m.title == "Title"
        assert m.author == "Author"

    def test_create_with_none(self):
        m = Metadata(title=None, author=None)
        assert m.title is None
        assert m.author is None

    def test_equality(self):
        assert Metadata(title="T", author="A") == Metadata(title="T", author="A")
        assert Metadata(title="T", author="A") != Metadata(title="X", author="A")

    def test_special_characters(self):
        m = Metadata(title="Test: A Book! @2024", author="José García")
        assert m.title == "Test: A Book! @2024"
        assert m.author == "José García"

    def test_empty_strings_differ_from_none(self):
        m = Metadata(title="", author="")
        assert m.title == ""
        assert m.title is not None
