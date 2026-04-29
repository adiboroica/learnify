"""Anthropic provider using Messages API."""

import os
from typing import Any, Dict, List, Optional, Tuple

import anthropic
from dotenv import load_dotenv

from libs.ai_client.rate_limiter import RateLimiter

load_dotenv()

# Cached SDK client — see libs/ai_client/providers/openai.py for the rationale
# (audit M2).
_client: Optional[anthropic.Anthropic] = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    return _client


class AnthropicProvider:
    """Anthropic provider using Messages API (Claude)."""

    def __init__(self, model: str, rate_limiter: RateLimiter):
        self.model = model
        self._client = _get_client()
        self._rate_limiter = rate_limiter

    def generate(
        self,
        system_prompt: str,
        content: str | List[Dict[str, Any]],
        model_params: Dict[str, Any] | None = None,
    ) -> str:
        """Generate response from text or multimodal content."""
        self._rate_limiter.wait_if_needed(self.model)

        if isinstance(content, str):
            messages = [{"role": "user", "content": content}]
        else:
            formatted = self._format(content)
            messages = [{"role": "user", "content": formatted}]

        kwargs = {
            "model": self.model,
            "system": system_prompt,
            "messages": messages,
            "max_tokens": 8192,
        }
        if model_params:
            # max_tokens can be overridden via model_params
            kwargs.update(model_params)

        # Use with_raw_response so we can read rate-limit headers off the
        # underlying HTTP response (audit H7).
        raw = self._client.messages.with_raw_response.create(**kwargs)
        self._rate_limiter.update_from_headers(self.model, dict(raw.headers))
        response = raw.parse()
        return response.content[0].text.strip()

    def _format(self, content: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert content blocks to Anthropic Messages API format."""
        result = []
        for block in content:
            if block.get("type") == "input_text":
                result.append({"type": "text", "text": block["text"]})
            elif block.get("type") == "input_image":
                media_type, base64_data = self._extract_image_info(
                    block["image_url"]
                )
                result.append({
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": media_type,
                        "data": base64_data,
                    },
                })
        return result

    @staticmethod
    def _extract_image_info(data_url: str) -> Tuple[str, str]:
        """Extract media type and base64 data from a data URL."""
        header, data = data_url.split(",", 1)
        media_type = header.split(":")[1].split(";")[0]
        return media_type, data
