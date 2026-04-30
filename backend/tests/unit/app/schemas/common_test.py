"""Unit tests for app.schemas.common — Pydantic validation."""

import pytest
from pydantic import ValidationError

from app.schemas.common import (
    SectionSchema,
    ResultSection,
    ProgressUpdate,
    TextContent,
    ImageContent,
)


class TestSectionSchemaLevelBoundaries:
    def test_level_zero_is_valid(self):
        s = SectionSchema(level=0, title="Doc", content=[])
        assert s.level == 0

    def test_level_six_is_valid(self):
        s = SectionSchema(level=6, title="Deep", content=[])
        assert s.level == 6

    def test_level_seven_rejected(self):
        with pytest.raises(ValidationError):
            SectionSchema(level=7, title="Too deep", content=[])

    def test_negative_level_rejected(self):
        with pytest.raises(ValidationError):
            SectionSchema(level=-1, title="Negative", content=[])

    def test_default_level_is_one(self):
        s = SectionSchema(title="No level", content=[])
        assert s.level == 1


class TestSectionSchemaSelfReferential:
    def test_children_default_empty(self):
        s = SectionSchema(level=1, title="Solo", content=[])
        assert s.children == []

    def test_accepts_nested_children(self):
        leaf = SectionSchema(level=2, title="Sub", content=[])
        root = SectionSchema(level=1, title="Root", content=[], children=[leaf])
        assert root.children[0].title == "Sub"


class TestResultSectionLevelBoundaries:
    def test_level_seven_rejected(self):
        with pytest.raises(ValidationError):
            ResultSection(level=7, title="X", content="x")

    def test_negative_level_rejected(self):
        with pytest.raises(ValidationError):
            ResultSection(level=-1, title="X", content="x")

    def test_self_referential_children_default_empty(self):
        rs = ResultSection(level=1, title="X", content="x")
        assert rs.children == []

    def test_accepts_nested_children(self):
        leaf = ResultSection(level=2, title="Sub", content="sub text")
        root = ResultSection(level=1, title="Root", content="root text", children=[leaf])
        assert root.children[0].content == "sub text"


class TestProgressUpdate:
    def test_minimal_required_fields(self):
        p = ProgressUpdate(status="started", message="hello")
        assert p.status == "started"
        assert p.current is None
        assert p.total is None
        assert p.result is None
        assert p.result_section is None

    def test_complete_event_with_result(self):
        rs = ResultSection(level=0, title="Doc", content="*by Author*",
                           children=[ResultSection(level=1, title="X", content="x")])
        p = ProgressUpdate(
            status="complete",
            message="done",
            current=12,
            total=12,
            result="markdown text",
            result_section=rs,
        )
        assert p.result_section.title == "Doc"
        assert p.result_section.children[0].title == "X"

    def test_missing_status_rejected(self):
        with pytest.raises(ValidationError):
            ProgressUpdate(message="no status")

    def test_missing_message_rejected(self):
        with pytest.raises(ValidationError):
            ProgressUpdate(status="started")


class TestContentBlockDiscriminator:
    def test_text_block_constructs(self):
        b = TextContent(text="hello")
        assert b.type == "text"

    def test_image_block_constructs(self):
        b = ImageContent(image_url="data:image/png;base64,abc")
        assert b.type == "image"

    def test_section_with_mixed_content_blocks(self):
        s = SectionSchema(
            level=1,
            title="Mixed",
            content=[
                {"type": "text", "text": "before"},
                {"type": "image", "image_url": "data:image/png;base64,xyz"},
            ],
        )
        assert len(s.content) == 2
        assert s.content[0].type == "text"
        assert s.content[1].type == "image"

    def test_section_rejects_invalid_content_type(self):
        with pytest.raises(ValidationError):
            SectionSchema(
                level=1,
                title="Bad",
                content=[{"type": "audio", "data": "x"}],
            )
