"""Unit tests for provider resolution and creation."""

from unittest.mock import patch, MagicMock

import pytest

from libs.ai_client import create_provider, get_effective_limit
from libs.ai_client.providers.openai import OpenAIProvider
from libs.ai_client.providers.anthropic import AnthropicProvider
from libs.ai_client.rate_limiter import RateLimiter
from libs.ai_client.registry import reset_registry


@pytest.fixture(autouse=True)
def clean_registry():
    reset_registry()
    yield
    reset_registry()


class TestCreateProvider:
    @patch.dict("os.environ", {"OPENAI_API_KEY": "test"})
    def test_openai_model_returns_openai_provider(self):
        provider = create_provider("gpt-5.4")
        assert isinstance(provider, OpenAIProvider)

    @patch.dict("os.environ", {"OPENAI_API_KEY": "test"})
    def test_openai_mini_model(self):
        provider = create_provider("gpt-5.4-mini")
        assert isinstance(provider, OpenAIProvider)

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test"})
    def test_anthropic_model_returns_anthropic_provider(self):
        provider = create_provider("claude-sonnet-4-6-latest")
        assert isinstance(provider, AnthropicProvider)

    def test_unknown_model_raises(self):
        with pytest.raises(ValueError, match="Unknown model"):
            create_provider("nonexistent-model")

    def test_error_lists_available_models(self):
        with pytest.raises(ValueError) as exc_info:
            create_provider("bad-model")
        assert "gpt-5.4" in str(exc_info.value)


class TestGetEffectiveLimit:
    def test_returns_positive_value(self):
        limit = get_effective_limit("gpt-5.4")
        assert limit > 0

    def test_context_window_minus_output_tokens(self):
        from libs.ai_client.registry import get_model_info
        info = get_model_info("gpt-5.4")
        limit = get_effective_limit("gpt-5.4")
        # Without rate limit info, should be context_window - max_output
        assert limit == info.context_window - info.max_output_tokens

    def test_rate_limit_reduces_effective_limit(self):
        from libs.ai_client import _rate_limiter
        from libs.ai_client.registry import get_model_info

        info = get_model_info("gpt-5.4")
        limit_before = get_effective_limit("gpt-5.4")

        # Simulate rate limit with low remaining tokens
        _rate_limiter.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "200000",
            "x-ratelimit-limit-tokens": "1000000",
        })

        limit_after = get_effective_limit("gpt-5.4")
        assert limit_after < limit_before
        assert limit_after == 200000 - info.max_output_tokens

        # Cleanup
        _rate_limiter._states.clear()
        _rate_limiter._limits.clear()

    def test_unknown_model_raises(self):
        with pytest.raises(ValueError):
            get_effective_limit("bad-model")


class TestModelParams:
    @patch.dict("os.environ", {"OPENAI_API_KEY": "test"})
    def test_openai_format_content(self):
        """OpenAI Responses API requires `input_text` / `input_image` types
        with `image_url` as a plain string (audit H5)."""
        provider = create_provider("gpt-5.4")
        result = provider._format([
            {"type": "input_text", "text": "Hello"},
            {"type": "input_image", "image_url": "data:image/png;base64,abc"},
        ])
        assert result[0] == {"type": "input_text", "text": "Hello"}
        assert result[1] == {
            "type": "input_image",
            "image_url": "data:image/png;base64,abc",
        }

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test"})
    def test_anthropic_format_content(self):
        provider = create_provider("claude-sonnet-4-6-latest")
        result = provider._format([
            {"type": "input_text", "text": "Hello"},
            {"type": "input_image", "image_url": "data:image/png;base64,abc"},
        ])
        assert result[0] == {"type": "text", "text": "Hello"}
        assert result[1]["type"] == "image"
        assert result[1]["source"]["type"] == "base64"
        assert result[1]["source"]["media_type"] == "image/png"
        assert result[1]["source"]["data"] == "abc"


class TestOpenAIGenerateInputShape:
    """Regression: OpenAI Responses API rejects bare ``{"type": "input_text"}``
    items at the top level — they must be wrapped in a
    ``{"role": "user", "content": [...]}`` message item. Without the wrapper
    every section fails with ``Invalid value: 'input_text'``.
    """

    def _stub_client(self, provider):
        """Stub the openai client so generate() can run without a network call."""
        mock_response = MagicMock()
        mock_response.output_text = "ok"
        mock_raw = MagicMock()
        mock_raw.parse.return_value = mock_response
        mock_raw.headers = {}
        provider._client = MagicMock()
        provider._client.responses.with_raw_response.create.return_value = mock_raw
        return provider._client

    @patch.dict("os.environ", {"OPENAI_API_KEY": "test"})
    def test_list_content_is_wrapped_in_user_message(self):
        provider = create_provider("gpt-5.4")
        client = self._stub_client(provider)

        provider.generate(
            "system prompt",
            [
                {"type": "input_text", "text": "Hello"},
                {"type": "input_image", "image_url": "data:image/png;base64,abc"},
            ],
        )

        call_kwargs = client.responses.with_raw_response.create.call_args.kwargs
        assert call_kwargs["input"] == [
            {
                "role": "user",
                "content": [
                    {"type": "input_text", "text": "Hello"},
                    {
                        "type": "input_image",
                        "image_url": "data:image/png;base64,abc",
                    },
                ],
            }
        ]

    @patch.dict("os.environ", {"OPENAI_API_KEY": "test"})
    def test_string_content_passes_through_unchanged(self):
        provider = create_provider("gpt-5.4")
        client = self._stub_client(provider)

        provider.generate("system prompt", "Hello plain string")

        call_kwargs = client.responses.with_raw_response.create.call_args.kwargs
        assert call_kwargs["input"] == "Hello plain string"

    @patch.dict("os.environ", {"OPENAI_API_KEY": "test"})
    def test_model_params_spread_as_top_level_kwargs(self):
        """Nested ``reasoning`` and ``text`` params must reach Responses.create
        as named kwargs (not buried under ``input`` or ``instructions``)."""
        provider = create_provider("gpt-5.4")
        client = self._stub_client(provider)

        provider.generate(
            "system prompt",
            "Hello",
            model_params={
                "reasoning": {"effort": "low"},
                "text": {"verbosity": "low"},
            },
        )

        call_kwargs = client.responses.with_raw_response.create.call_args.kwargs
        assert call_kwargs["reasoning"] == {"effort": "low"}
        assert call_kwargs["text"] == {"verbosity": "low"}
