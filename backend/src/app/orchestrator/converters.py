"""Data converters between tool types and API types."""

from typing import Any, Dict, List

from tools.file_processor.models import (
    FileSection,
    TextBlock,
    ImageBlock,
    ContentBlock as ToolContentBlock,
    Metadata,
)
from app.schemas.common import SectionSchema, ResultSection
from app.schemas.extract import ExtractResponse, DocumentMetadata, FileSectionResponse
from app.orchestrator.tree_builder import build_tree


def file_sections_to_response(
    sections: List[FileSection], metadata: Metadata
) -> ExtractResponse:
    """Convert file processor output to API response, nesting sections by level."""
    flat_responses = [
        FileSectionResponse(
            level=s.level,
            title=s.title,
            content=[_tool_block_to_api(b) for b in s.content],
        )
        for s in sections
    ]
    nested = build_tree(flat_responses)
    return ExtractResponse(
        metadata=DocumentMetadata(
            title=metadata.title,
            author=metadata.author,
        ),
        sections=nested,
    )


def tool_result_sections_to_api(flat: List[Any]) -> List[ResultSection]:
    """Convert flat tool ResultSection dataclasses to nested schema ResultSection.

    Accepts any objects with `level`, `title`, `content` attrs (tool dataclasses),
    builds Pydantic schema instances, then nests via the level-based tree builder.
    """
    schema_items = [
        ResultSection(level=item.level, title=item.title, content=item.content)
        for item in flat
    ]
    return build_tree(schema_items)


def file_sections_to_ai_input(
    sections: List[FileSection],
) -> List[Dict[str, Any]]:
    """Convert file processor sections to AI client input format.

    Converts tool-native types (text, image) to AI client types
    (input_text, input_image).

    Returns list of section dicts with title, level, and content blocks.
    """
    result = []
    for section in sections:
        content_blocks = []
        for block in section.content:
            if isinstance(block, TextBlock):
                content_blocks.append({"type": "input_text", "text": block.text})
            elif isinstance(block, ImageBlock):
                content_blocks.append({"type": "input_image", "image_url": block.image_url})
        result.append({
            "title": section.title,
            "level": section.level,
            "content": content_blocks,
        })
    return result


def _tool_block_to_api(block: ToolContentBlock) -> dict:
    """Convert a tool content block to API format.

    The public API uses framework-neutral type names (`text`, `image`).
    The AI-client side keeps OpenAI's Responses-API names (`input_text`,
    `input_image`) and is handled separately by `file_sections_to_ai_input`.
    """
    if isinstance(block, TextBlock):
        return {"type": "text", "text": block.text}
    elif isinstance(block, ImageBlock):
        return {"type": "image", "image_url": block.image_url}
    raise ValueError(f"Unknown block type: {type(block)}")
