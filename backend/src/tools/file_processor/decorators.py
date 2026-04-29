"""Decorators for registering file extractors."""

from typing import Callable, Type

from tools.file_processor.interface import FileExtractor

ExtractorClass = Type[FileExtractor]

_REGISTERED_EXTENSION_ATTR = "_registered_extension"


def register_extractor(extension: str) -> Callable[[ExtractorClass], ExtractorClass]:
    """Mark an extractor class for automatic registration.

    Usage:
        @register_extractor(".pdf")
        class PdfExtractor:
            ...
    """

    def decorator(cls: ExtractorClass) -> ExtractorClass:
        setattr(cls, _REGISTERED_EXTENSION_ATTR, extension.lower())
        return cls

    return decorator


def is_registered_extractor(cls: type) -> bool:
    """Check if a class has been decorated with @register_extractor."""
    return hasattr(cls, _REGISTERED_EXTENSION_ATTR)


def get_registered_extension(cls: ExtractorClass) -> str:
    """Get the extension that a class was registered for."""
    return getattr(cls, _REGISTERED_EXTENSION_ATTR)
