"""AI client — unified abstraction over AI providers with token management."""

from libs.ai_client.interface import AIProvider, ContentBlock
from libs.ai_client.tokens import estimate_tokens, split_content
from libs.ai_client.registry import get_model_info, ModelInfo
from libs.ai_client.rate_limiter import RateLimiter
from libs.ai_client.providers.openai import OpenAIProvider
from libs.ai_client.providers.anthropic import AnthropicProvider

# Provider name (as it appears in models.json) → provider class.
# models.json is the single source of truth for which models exist; this dict
# only maps each provider entry to its concrete implementation.
_PROVIDER_CLASSES = {
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
}

# Shared rate limiter instance
_rate_limiter = RateLimiter()


def create_provider(model: str) -> AIProvider:
    """Create a provider for the given model.

    Args:
        model: Model identifier (e.g., "gpt-5.4", "claude-sonnet-4-6-latest")

    Returns:
        Provider instance implementing AIProvider interface.

    Raises:
        ValueError: If the model is unknown or its provider is unsupported.
    """
    info = get_model_info(model)  # raises ValueError for unknown models
    if info.provider not in _PROVIDER_CLASSES:
        raise ValueError(
            f"Unknown provider '{info.provider}' for model '{model}'. "
            f"Supported: {sorted(_PROVIDER_CLASSES.keys())}"
        )
    return _PROVIDER_CLASSES[info.provider](model, _rate_limiter)


# Hard floor on the effective per-call input limit. Without this, a brief
# rate-limit dip can produce a non-positive value that flows into
# `range(0, len(tokens), max_tokens)` and crashes (audit M3).
MIN_EFFECTIVE_LIMIT = 1024


def get_effective_limit(model: str) -> int:
    """Get the effective input token limit for a model.

    Takes into account both the model's context window and current
    rate limit state (TPM). Returns:
        max(min(context_window, remaining_tpm) - max_output_tokens, MIN_EFFECTIVE_LIMIT)

    If rate limit info is not yet available, uses context_window only. Clamped
    to a positive minimum so transient TPM dips can't produce nonsensical
    chunk sizes.
    """
    info = get_model_info(model)
    remaining_tpm = _rate_limiter.get_remaining_tokens(model)

    if remaining_tpm is not None:
        effective_window = min(info.context_window, remaining_tpm)
    else:
        effective_window = info.context_window

    return max(effective_window - info.max_output_tokens, MIN_EFFECTIVE_LIMIT)


__all__ = [
    "create_provider",
    "get_effective_limit",
    "estimate_tokens",
    "split_content",
    "get_model_info",
    "ModelInfo",
    "AIProvider",
    "ContentBlock",
]
