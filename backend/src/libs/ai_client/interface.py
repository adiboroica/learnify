"""AI provider protocol."""

from typing import Any, Dict, List, Literal, Protocol, TypedDict, Union


class TextBlock(TypedDict):
    """AI-client text content block."""

    type: Literal["input_text"]
    text: str


class ImageBlock(TypedDict):
    """AI-client image content block (base64 data URL)."""

    type: Literal["input_image"]
    image_url: str


ContentBlock = Union[TextBlock, ImageBlock]


class AIProvider(Protocol):
    """Interface for AI providers.

    Duck typing — no inheritance needed. Just implement:
    - generate(system_prompt, content, model_params) -> str
    """

    def generate(
        self,
        system_prompt: str,
        content: str | List[ContentBlock],
        model_params: Dict[str, Any] | None = None,
    ) -> str:
        """Generate a response from text or multimodal content."""
        ...
