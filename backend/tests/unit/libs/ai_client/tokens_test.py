"""Unit tests for token estimation and content splitting."""

import base64
from io import BytesIO

import pytest
from PIL import Image

from libs.ai_client.tokens import estimate_tokens, split_content


def _make_text_block(text: str) -> dict:
    return {"type": "input_text", "text": text}


def _make_image_block(width=100, height=100) -> dict:
    img = Image.new("RGB", (width, height), "red")
    buf = BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    return {"type": "input_image", "image_url": f"data:image/png;base64,{b64}"}


class TestEstimateTokens:
    def test_text_string(self):
        tokens = estimate_tokens("Hello world", "gpt-5.4")
        assert tokens > 0

    def test_empty_string(self):
        assert estimate_tokens("", "gpt-5.4") == 0

    def test_text_block(self):
        content = [_make_text_block("Hello world")]
        tokens = estimate_tokens(content, "gpt-5.4")
        assert tokens > 0

    def test_image_block(self):
        content = [_make_image_block()]
        tokens = estimate_tokens(content, "gpt-5.4")
        assert tokens > 0

    def test_multimodal_content(self):
        content = [
            _make_text_block("Some text"),
            _make_image_block(),
            _make_text_block("More text"),
        ]
        tokens = estimate_tokens(content, "gpt-5.4")
        text_only = estimate_tokens("Some text More text", "gpt-5.4")
        assert tokens > text_only  # Images add tokens

    def test_longer_text_more_tokens(self):
        short = estimate_tokens("Hi", "gpt-5.4")
        long = estimate_tokens("This is a much longer text with more tokens", "gpt-5.4")
        assert long > short

    def test_different_models_use_different_encodings(self):
        gpt_tokens = estimate_tokens("Hello world", "gpt-5.4")
        claude_tokens = estimate_tokens("Hello world", "claude-sonnet-4-6-latest")
        # Both should produce tokens, but may differ
        assert gpt_tokens > 0
        assert claude_tokens > 0

    def test_image_tokens_openai_vs_anthropic(self):
        content = [_make_image_block(width=800, height=600)]
        gpt = estimate_tokens(content, "gpt-5.4")
        claude = estimate_tokens(content, "claude-sonnet-4-6-latest")
        # Different formulas, different results
        assert gpt > 0
        assert claude > 0


class TestSplitContent:
    def test_single_block_fits(self):
        content = [_make_text_block("Hello")]
        chunks = split_content(content, max_tokens=1000, model="gpt-5.4")
        assert len(chunks) == 1
        assert chunks[0] == content

    def test_splits_when_exceeds_limit(self):
        content = [_make_text_block("word " * 500)]  # ~500 tokens
        chunks = split_content(content, max_tokens=100, model="gpt-5.4")
        assert len(chunks) > 1

    def test_image_never_split(self):
        img = _make_image_block()
        content = [img]
        chunks = split_content(content, max_tokens=1, model="gpt-5.4")
        # Image gets its own chunk even if it exceeds limit
        assert len(chunks) == 1
        assert chunks[0][0]["type"] == "input_image"

    def test_image_starts_new_chunk_when_no_room(self):
        content = [
            _make_text_block("word " * 50),
            _make_image_block(),
        ]
        chunks = split_content(content, max_tokens=60, model="gpt-5.4")
        assert len(chunks) >= 2

    def test_empty_content(self):
        chunks = split_content([], max_tokens=1000, model="gpt-5.4")
        assert chunks == []

    def test_preserves_block_types(self):
        content = [
            _make_text_block("Hello"),
            _make_image_block(),
            _make_text_block("World"),
        ]
        chunks = split_content(content, max_tokens=100000, model="gpt-5.4")
        # Should fit in one chunk
        assert len(chunks) == 1
        types = [b["type"] for b in chunks[0]]
        assert types == ["input_text", "input_image", "input_text"]

    def test_large_text_split_into_multiple_chunks(self):
        # Create text that's definitely > 100 tokens
        big_text = "word " * 1000
        content = [_make_text_block(big_text)]
        chunks = split_content(content, max_tokens=100, model="gpt-5.4")
        assert len(chunks) > 1
        # All chunks should be text blocks
        for chunk in chunks:
            assert len(chunk) == 1
            assert chunk[0]["type"] == "input_text"
