"""Schemas for the /api/extract/content endpoint."""

from pydantic import BaseModel, Field
from typing import List, Optional

from app.schemas.common import ContentBlock


class DocumentMetadata(BaseModel):
    """Document metadata."""

    title: Optional[str] = None
    author: Optional[str] = None


class FileSectionResponse(BaseModel):
    """A section in the extract response (self-referential to support nested trees)."""

    level: int
    title: str
    content: List[ContentBlock]
    children: List["FileSectionResponse"] = Field(default_factory=list)


FileSectionResponse.model_rebuild()


class ExtractResponse(BaseModel):
    """Response from /api/extract/content — sections are nested by hierarchy."""

    metadata: DocumentMetadata
    sections: List[FileSectionResponse]
