"""Unit tests for the model registry."""

import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from libs.ai_client.registry import (
    get_model_info,
    get_available_models,
    reset_registry,
    _load_from_json,
    ModelInfo,
)


@pytest.fixture(autouse=True)
def clean_registry():
    """Reset registry before and after each test."""
    reset_registry()
    yield
    reset_registry()


class TestLoadFromJson:
    def test_loads_all_models(self):
        _load_from_json()
        models = get_available_models()
        assert "gpt-5.4" in models
        assert "gpt-5.4-mini" in models
        assert "gpt-5.4-nano" in models
        assert "claude-haiku-4-5-latest" in models
        assert "claude-sonnet-4-6-latest" in models
        assert "claude-opus-4-6-latest" in models

    def test_model_info_has_correct_fields(self):
        _load_from_json()
        info = get_model_info("gpt-5.4")
        assert info.context_window > 0
        assert info.max_output_tokens > 0
        assert info.provider == "openai"

    def test_anthropic_models_have_correct_provider(self):
        _load_from_json()
        info = get_model_info("claude-sonnet-4-6-latest")
        assert info.provider == "anthropic"


class TestGetModelInfo:
    def test_returns_model_info(self):
        info = get_model_info("gpt-5.4")
        assert isinstance(info, ModelInfo)

    def test_unknown_model_raises(self):
        with pytest.raises(ValueError, match="Unknown model"):
            get_model_info("nonexistent-model")

    def test_error_lists_available_models(self):
        with pytest.raises(ValueError, match="gpt-5.4"):
            get_model_info("nonexistent-model")


class TestGetAvailableModels:
    def test_returns_sorted_list(self):
        models = get_available_models()
        assert models == sorted(models)

    def test_returns_all_models(self):
        models = get_available_models()
        assert len(models) == 7

    def test_every_model_has_a_provider_class(self):
        """Single-source-of-truth guard: every model in models.json must have a
        matching provider class registered in libs.ai_client._PROVIDER_CLASSES.
        Catches drift if someone adds a new model with an unsupported provider."""
        from libs.ai_client import _PROVIDER_CLASSES

        for model_id in get_available_models():
            info = get_model_info(model_id)
            assert info.provider in _PROVIDER_CLASSES, (
                f"Model {model_id!r} declares provider {info.provider!r} "
                f"which has no class in _PROVIDER_CLASSES "
                f"(supported: {sorted(_PROVIDER_CLASSES.keys())})"
            )


class TestAnthropicDynamicOverride:
    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-key"})
    def test_overrides_static_entries(self):
        """Anthropic API response should override models.json entries."""
        _load_from_json()

        mock_model = type("Model", (), {
            "id": "claude-sonnet-4-6-latest",
            "max_input_tokens": 500000,
            "max_tokens": 32768,
        })()
        mock_response = type("Response", (), {"data": [mock_model]})()
        mock_client = MagicMock()
        mock_client.models.list.return_value = mock_response

        with patch("anthropic.Anthropic", return_value=mock_client):
            from libs.ai_client.registry import _try_load_anthropic
            _try_load_anthropic()

        info = get_model_info("claude-sonnet-4-6-latest")
        assert info.context_window == 500000
        assert info.max_output_tokens == 32768

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test-key"})
    def test_falls_back_on_api_failure(self):
        """Should keep static entries when API fails."""
        _load_from_json()
        original_info = get_model_info("claude-sonnet-4-6-latest")

        with patch("anthropic.Anthropic", side_effect=Exception("API down")):
            from libs.ai_client.registry import _try_load_anthropic
            _try_load_anthropic()

        info = get_model_info("claude-sonnet-4-6-latest")
        assert info.context_window == original_info.context_window

    @patch.dict("os.environ", {}, clear=True)
    def test_skips_when_no_api_key(self):
        """Should skip dynamic loading when no API key is set."""
        _load_from_json()
        from libs.ai_client.registry import _try_load_anthropic
        _try_load_anthropic()
        assert get_model_info("claude-sonnet-4-6-latest") is not None


class TestMissingModelsJson:
    def test_missing_file_raises(self, tmp_path, monkeypatch):
        """Should raise FileNotFoundError if models.json is missing."""
        monkeypatch.setattr(
            "libs.ai_client.registry.Path",
            lambda *a: tmp_path / "nonexistent" / "models.json",
        )
        reset_registry()
        with pytest.raises(FileNotFoundError):
            _load_from_json()
