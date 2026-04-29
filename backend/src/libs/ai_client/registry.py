"""Model registry — loads model capabilities from models.json and optionally from Anthropic API."""

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)


@dataclass
class ModelInfo:
    """Model capabilities."""

    context_window: int
    max_output_tokens: int
    provider: str


_registry: Dict[str, ModelInfo] = {}
_loaded = False


def _load_from_json() -> None:
    """Load model capabilities from models.json."""
    global _loaded
    json_path = Path(__file__).parent / "models.json"

    if not json_path.exists():
        raise FileNotFoundError(f"models.json not found at {json_path}")

    with open(json_path, "r") as f:
        data = json.load(f)

    for model_id, info in data.items():
        _registry[model_id] = ModelInfo(
            context_window=info["context_window"],
            max_output_tokens=info["max_output_tokens"],
            provider=info["provider"],
        )

    _loaded = True


def _try_load_anthropic() -> None:
    """Try to query Anthropic API for model capabilities and override static entries."""
    try:
        import anthropic
        import os

        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            return

        client = anthropic.Anthropic(api_key=api_key)
        models = client.models.list()

        for model in models.data:
            if model.id in _registry:
                _registry[model.id] = ModelInfo(
                    context_window=model.max_input_tokens,
                    max_output_tokens=model.max_tokens,
                    provider="anthropic",
                )
                logger.info(f"Updated model info from API: {model.id}")

    except Exception as e:
        logger.warning(f"Failed to query Anthropic models API, using static fallback: {e}")


def _ensure_loaded() -> None:
    """Load registry if not already loaded."""
    global _loaded
    if not _loaded:
        _load_from_json()
        _try_load_anthropic()


def get_model_info(model: str) -> ModelInfo:
    """Get capabilities for a model.

    Raises:
        ValueError: If the model is not in the registry.
    """
    _ensure_loaded()

    if model not in _registry:
        available = sorted(_registry.keys())
        raise ValueError(f"Unknown model: {model}. Available: {available}")

    return _registry[model]


def get_available_models() -> list[str]:
    """Get list of all registered model IDs."""
    _ensure_loaded()
    return sorted(_registry.keys())


def reset_registry() -> None:
    """Reset the registry (for testing)."""
    global _loaded
    _registry.clear()
    _loaded = False
