"""File processor — extracts structured content from documents."""

from tools.file_processor.models import (
    FileSection,
    TextBlock,
    ImageBlock,
    ContentBlock,
    Metadata,
)
from tools.file_processor.registry import ExtractorRegistry
from tools.file_processor.factory import create_extractor_registry

# Singleton registry
_registry = create_extractor_registry()

get_extractor = _registry.get_extractor
get_supported_extensions = _registry.get_supported_extensions
is_supported = _registry.is_supported

SUPPORTED_FILE_TYPES = get_supported_extensions()

__all__ = [
    "FileSection",
    "TextBlock",
    "ImageBlock",
    "ContentBlock",
    "Metadata",
    "ExtractorRegistry",
    "get_extractor",
    "get_supported_extensions",
    "is_supported",
    "SUPPORTED_FILE_TYPES",
]
