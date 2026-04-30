"""Shared API schemas used across endpoints."""

from pydantic import BaseModel, Field
from typing import List, Literal, Optional, Union, Annotated


class TextContent(BaseModel):
    """Text content block."""

    type: Literal["text"] = "text"
    text: str = Field(..., description="The text content")


class ImageContent(BaseModel):
    """Image content block with base64 data URL."""

    type: Literal["image"] = "image"
    image_url: str = Field(
        ..., description="Data URL with base64 image (data:image/...;base64,...)"
    )


ContentBlock = Annotated[
    Union[TextContent, ImageContent],
    Field(discriminator="type"),
]


class SectionSchema(BaseModel):
    """A section of content to process (self-referential to support nested trees)."""

    level: int = Field(default=1, ge=0, le=6, description="Heading level (0-6)")
    title: str = Field(..., description="Section title")
    content: List[ContentBlock] = Field(
        ..., description="List of content blocks (text and/or images)"
    )
    children: List["SectionSchema"] = Field(
        default_factory=list, description="Nested sub-sections"
    )


SectionSchema.model_rebuild()


class ResultSection(BaseModel):
    """A per-section result (summary or quiz text) in the SSE 'complete' event.

    Self-referential: each node may contain `children` reflecting the document
    hierarchy. The orchestrator builds the tree from a flat list before sending.
    """

    level: int = Field(..., ge=0, le=6, description="Heading level (0-6)")
    title: str = Field(..., description="Section title")
    content: str = Field(..., description="Raw AI-generated text for this section")
    children: List["ResultSection"] = Field(
        default_factory=list, description="Nested sub-sections"
    )


ResultSection.model_rebuild()


class ProgressUpdate(BaseModel):
    """Progress update sent via SSE."""

    status: str = Field(
        ...,
        description="Status: started, processing, chunking, reducing, complete, cancelled, error",
    )
    message: str = Field(..., description="Human-readable message")
    current: Optional[int] = Field(default=None, description="Current section number")
    total: Optional[int] = Field(default=None, description="Total sections")
    job_id: Optional[str] = Field(
        default=None,
        description="Server-assigned job id; emitted on the first event of a run so the client can reconnect",
    )
    result: Optional[str] = Field(
        default=None,
        description="Markdown result (full on 'complete', partial on 'cancelled')",
    )
    result_section: Optional[ResultSection] = Field(
        default=None,
        description="Doc-title-rooted result tree (full on 'complete', partial on 'cancelled'). Single object — the root carries the document title and the chapters live in its `children`.",
    )
