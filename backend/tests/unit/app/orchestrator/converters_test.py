"""Unit tests for orchestrator data converters."""

from tools.file_processor.models import (
    FileSection,
    TextBlock,
    ImageBlock,
    Metadata,
)
from tools.summarizer.models import SectionResult as SummarizerSectionResult
from app.orchestrator.converters import (
    file_sections_to_response,
    file_sections_to_ai_input,
    tool_result_sections_to_api,
)


class TestFileSectionsToResponse:
    def test_converts_sections_and_metadata(self):
        sections = [
            FileSection(
                level=1,
                title="Chapter 1",
                content=[TextBlock(text="Hello"), ImageBlock(image_url="data:image/png;base64,abc")],
            )
        ]
        metadata = Metadata(title="My Book", author="Author")

        response = file_sections_to_response(sections, metadata)

        assert response.metadata.title == "My Book"
        assert response.metadata.author == "Author"
        assert len(response.sections) == 1
        assert response.sections[0].title == "Chapter 1"
        assert response.sections[0].level == 1
        assert len(response.sections[0].content) == 2

    def test_converts_text_blocks(self):
        sections = [
            FileSection(level=0, title="Doc", content=[TextBlock(text="Hello")])
        ]
        response = file_sections_to_response(sections, Metadata(title=None, author=None))

        block = response.sections[0].content[0]
        assert block.type == "text"
        assert block.text == "Hello"

    def test_converts_image_blocks(self):
        sections = [
            FileSection(
                level=0, title="Doc",
                content=[ImageBlock(image_url="data:image/png;base64,abc")],
            )
        ]
        response = file_sections_to_response(sections, Metadata(title=None, author=None))

        block = response.sections[0].content[0]
        assert block.type == "image"
        assert block.image_url == "data:image/png;base64,abc"

    def test_empty_sections(self):
        response = file_sections_to_response([], Metadata(title=None, author=None))
        assert response.sections == []

    def test_none_metadata(self):
        sections = [FileSection(level=0, title="Doc", content=[])]
        response = file_sections_to_response(sections, Metadata(title=None, author=None))
        assert response.metadata.title is None
        assert response.metadata.author is None


class TestFileSectionsToAiInput:
    def test_converts_text_to_input_text(self):
        sections = [
            FileSection(level=1, title="Ch1", content=[TextBlock(text="Hello")])
        ]
        result = file_sections_to_ai_input(sections)

        assert len(result) == 1
        assert result[0]["title"] == "Ch1"
        assert result[0]["level"] == 1
        assert result[0]["content"] == [{"type": "input_text", "text": "Hello"}]

    def test_converts_image_to_input_image(self):
        sections = [
            FileSection(
                level=1, title="Ch1",
                content=[ImageBlock(image_url="data:image/png;base64,abc")],
            )
        ]
        result = file_sections_to_ai_input(sections)

        assert result[0]["content"] == [
            {"type": "input_image", "image_url": "data:image/png;base64,abc"}
        ]

    def test_mixed_content(self):
        sections = [
            FileSection(
                level=1, title="Ch1",
                content=[
                    TextBlock(text="Before"),
                    ImageBlock(image_url="data:image/png;base64,abc"),
                    TextBlock(text="After"),
                ],
            )
        ]
        result = file_sections_to_ai_input(sections)

        content = result[0]["content"]
        assert len(content) == 3
        assert content[0]["type"] == "input_text"
        assert content[1]["type"] == "input_image"
        assert content[2]["type"] == "input_text"

    def test_empty_sections(self):
        assert file_sections_to_ai_input([]) == []

    def test_section_with_no_content(self):
        sections = [FileSection(level=0, title="Empty", content=[])]
        result = file_sections_to_ai_input(sections)
        assert result[0]["content"] == []


class TestFileSectionsToResponseNesting:
    """file_sections_to_response should nest sections by level."""

    def test_flat_input_with_multiple_levels_becomes_nested(self):
        sections = [
            FileSection(level=1, title="Book", content=[]),
            FileSection(level=2, title="Chapter 1", content=[TextBlock(text="C1")]),
            FileSection(level=2, title="Chapter 2", content=[TextBlock(text="C2")]),
        ]
        response = file_sections_to_response(sections, Metadata(title=None, author=None))

        assert len(response.sections) == 1
        assert response.sections[0].title == "Book"
        children = response.sections[0].children
        assert [c.title for c in children] == ["Chapter 1", "Chapter 2"]
        assert all(c.children == [] for c in children)

    def test_single_section_has_empty_children(self):
        sections = [FileSection(level=1, title="Solo", content=[])]
        response = file_sections_to_response(sections, Metadata(title=None, author=None))

        assert len(response.sections) == 1
        assert response.sections[0].children == []

    def test_three_levels_deep_nesting(self):
        sections = [
            FileSection(level=1, title="Book", content=[]),
            FileSection(level=2, title="Ch1", content=[]),
            FileSection(level=3, title="Sec1.1", content=[]),
        ]
        response = file_sections_to_response(sections, Metadata(title=None, author=None))

        assert response.sections[0].title == "Book"
        assert response.sections[0].children[0].title == "Ch1"
        assert response.sections[0].children[0].children[0].title == "Sec1.1"


class TestToolResultSectionsToApi:
    """tool_result_sections_to_api should convert flat tool dataclasses to nested schema models."""

    def test_flat_input_becomes_nested_tree(self):
        flat = [
            SummarizerSectionResult(level=1, title="Book", content="Top summary"),
            SummarizerSectionResult(level=2, title="Ch1", content="Chapter 1 summary"),
            SummarizerSectionResult(level=2, title="Ch2", content="Chapter 2 summary"),
        ]
        nested = tool_result_sections_to_api(flat)

        assert len(nested) == 1
        assert nested[0].title == "Book"
        assert [c.title for c in nested[0].children] == ["Ch1", "Ch2"]
        assert nested[0].content == "Top summary"
        assert nested[0].children[0].content == "Chapter 1 summary"

    def test_empty_input_returns_empty_list(self):
        assert tool_result_sections_to_api([]) == []

    def test_preserves_content_verbatim(self):
        flat = [SummarizerSectionResult(level=1, title="X", content="Raw AI text — verbatim")]
        nested = tool_result_sections_to_api(flat)
        assert nested[0].content == "Raw AI text — verbatim"
