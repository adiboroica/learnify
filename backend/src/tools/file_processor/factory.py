"""Factory for creating and configuring extractor registries."""

import inspect

from tools.file_processor.decorators import is_registered_extractor, get_registered_extension
from tools.file_processor.registry import ExtractorRegistry
from tools.file_processor import strategies  # noqa: F401


def create_extractor_registry() -> ExtractorRegistry:
    """Create an ExtractorRegistry with all available extractors.

    Automatically discovers and registers all extractors decorated
    with @register_extractor by inspecting the strategies module.
    """
    registry = ExtractorRegistry()

    for _module_name, module in inspect.getmembers(strategies, inspect.ismodule):
        for _name, obj in inspect.getmembers(module, inspect.isclass):
            if is_registered_extractor(obj):
                extension = get_registered_extension(obj)
                registry.register(extension, obj)

    return registry
