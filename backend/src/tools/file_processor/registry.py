"""Registry for file extractors."""

import os
from typing import Dict, Type

from tools.file_processor.interface import FileExtractor

ExtractorClass = Type[FileExtractor]


class ExtractorRegistry:
    """Registry for managing file extractor classes."""

    def __init__(self) -> None:
        self._registry: Dict[str, ExtractorClass] = {}

    def register(self, extension: str, extractor_class: ExtractorClass) -> None:
        """Register an extractor class for a file extension."""
        self._registry[extension.lower()] = extractor_class

    def get_extractor(self, file_path: str) -> FileExtractor:
        """Get the appropriate extractor for a file.

        Raises:
            ValueError: If no extractor is registered for the file type.
        """
        extension = self._get_extension(file_path)
        extractor_class = self._registry.get(extension)

        if extractor_class is None:
            supported = ", ".join(sorted(self._registry.keys()))
            raise ValueError(
                f"Unsupported file type: {extension}. Supported types: {supported}"
            )

        return extractor_class(file_path)

    def get_supported_extensions(self) -> list[str]:
        """Get list of supported file extensions."""
        return sorted(self._registry.keys())

    def is_supported(self, file_path: str) -> bool:
        """Check if a file type is supported."""
        extension = self._get_extension(file_path)
        return extension in self._registry

    @staticmethod
    def _get_extension(file_path: str) -> str:
        """Extract the lowercase file extension from a path."""
        _, ext = os.path.splitext(file_path)
        return ext.lower()
