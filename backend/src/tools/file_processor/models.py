"""Data models for file processor output."""

from dataclasses import dataclass
from typing import List, Union


@dataclass
class TextBlock:
    """A block of text content."""

    text: str


@dataclass
class ImageBlock:
    """A block containing an image as a base64 data URL."""

    image_url: str  # Format: data:image/png;base64,...


ContentBlock = Union[TextBlock, ImageBlock]


@dataclass
class FileSection:
    """A section of extracted content from a document."""

    level: int
    title: str
    content: List[ContentBlock]

    def __post_init__(self):
        if self.level < 0:
            raise ValueError("level must be a non-negative integer")


@dataclass
class Metadata:
    """Document metadata extracted from files."""

    title: str | None
    author: str | None
