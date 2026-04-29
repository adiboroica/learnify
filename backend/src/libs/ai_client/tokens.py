"""Token counting and content splitting utilities."""

import base64
import math
from typing import Any, Dict, List, Tuple

import tiktoken


def get_encoding(model: str) -> tiktoken.Encoding:
    """Get a tiktoken encoding for a model.

    For exact Anthropic counts, use the SDK's `client.count_tokens(...)` —
    a network call. We use ``o200k_base`` here as a closer approximation
    for modern Claude models than the older ``cl100k_base`` (audit M11).
    """
    return tiktoken.get_encoding("o200k_base")


def estimate_tokens(content: str | List[Dict[str, Any]], model: str) -> int:
    """Estimate tokens in content for a given model.

    Args:
        content: Text string or list of content blocks.
        model: Model identifier.

    Returns:
        Estimated token count.
    """
    encoding = get_encoding(model)

    if isinstance(content, str):
        return len(encoding.encode(content))

    total = 0
    for block in content:
        if block.get("type") == "input_text":
            total += len(encoding.encode(block["text"]))
        elif block.get("type") == "input_image":
            total += _estimate_image_tokens(block["image_url"], model)
    return total


def split_content(
    content: List[Dict[str, Any]],
    max_tokens: int,
    model: str,
) -> List[List[Dict[str, Any]]]:
    """Split content blocks into chunks that fit within max_tokens.

    Images are never split. Text blocks can be split if needed.

    Args:
        content: List of content blocks.
        max_tokens: Maximum tokens per chunk.
        model: Model identifier.

    Returns:
        List of content block lists, each fitting within max_tokens.
    """
    encoding = get_encoding(model)
    chunks: List[List[Dict[str, Any]]] = []
    current_chunk: List[Dict[str, Any]] = []
    current_tokens = 0

    for block in content:
        if block.get("type") == "input_image":
            image_tokens = _estimate_image_tokens(block["image_url"], model)

            if image_tokens > max_tokens:
                if current_chunk:
                    chunks.append(current_chunk)
                chunks.append([block])
                current_chunk = []
                current_tokens = 0
            elif current_tokens + image_tokens > max_tokens:
                if current_chunk:
                    chunks.append(current_chunk)
                current_chunk = [block]
                current_tokens = image_tokens
            else:
                current_chunk.append(block)
                current_tokens += image_tokens

        elif block.get("type") == "input_text":
            text = block["text"]
            text_tokens = len(encoding.encode(text))

            if current_tokens + text_tokens <= max_tokens:
                current_chunk.append(block)
                current_tokens += text_tokens
            else:
                if current_chunk:
                    chunks.append(current_chunk)

                if text_tokens <= max_tokens:
                    current_chunk = [block]
                    current_tokens = text_tokens
                else:
                    text_chunks = _split_text(text, max_tokens, encoding)
                    for text_chunk in text_chunks[:-1]:
                        chunks.append([{"type": "input_text", "text": text_chunk}])
                    current_chunk = [{"type": "input_text", "text": text_chunks[-1]}]
                    current_tokens = len(encoding.encode(text_chunks[-1]))

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def _split_text(
    text: str, max_tokens: int, encoding: tiktoken.Encoding
) -> List[str]:
    """Split text into chunks of max_tokens."""
    tokens = encoding.encode(text)
    chunks = []
    for i in range(0, len(tokens), max_tokens):
        token_chunk = tokens[i : i + max_tokens]
        chunks.append(encoding.decode(token_chunk))
    return chunks


def _estimate_image_tokens(data_url: str, model: str) -> int:
    """Estimate tokens for an image based on model."""
    media_type, base64_data = _extract_image_info(data_url)
    width, height = _estimate_image_dimensions(base64_data, media_type)

    if model.startswith("gpt-"):
        return _estimate_image_tokens_openai(width, height)
    elif model.startswith("claude-"):
        return _estimate_image_tokens_anthropic(width, height)
    return _estimate_image_tokens_openai(width, height)


def _extract_image_info(data_url: str) -> Tuple[str, str]:
    """Extract media type and base64 data from a data URL."""
    header, data = data_url.split(",", 1)
    media_type = header.split(":")[1].split(";")[0]
    return media_type, data


def _estimate_image_dimensions(base64_data: str, media_type: str) -> Tuple[int, int]:
    """Estimate image dimensions from base64 data."""
    image_bytes = base64.b64decode(base64_data)

    if media_type == "image/png":
        width = int.from_bytes(image_bytes[16:20], "big")
        height = int.from_bytes(image_bytes[20:24], "big")
    else:
        width, height = 800, 600

    return width, height


def _estimate_image_tokens_openai(
    width: int, height: int, detail: str = "auto",
) -> int:
    """Estimate tokens for an image using OpenAI's formula."""
    if detail == "low":
        return 85

    max_dim = max(width, height)
    if max_dim > 2048:
        scale = 2048 / max_dim
        width = int(width * scale)
        height = int(height * scale)

    min_dim = min(width, height)
    if min_dim > 768:
        scale = 768 / min_dim
        width = int(width * scale)
        height = int(height * scale)

    tiles_x = math.ceil(width / 512)
    tiles_y = math.ceil(height / 512)

    return 170 + (tiles_x * tiles_y * 85)


def _estimate_image_tokens_anthropic(width: int, height: int) -> int:
    """Estimate tokens for an image using Anthropic's formula."""
    return max(1, (width * height) // 750)
