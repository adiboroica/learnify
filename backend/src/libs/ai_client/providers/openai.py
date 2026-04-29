"""OpenAI provider using Responses API."""

import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from openai import OpenAI

from libs.ai_client.rate_limiter import RateLimiter

load_dotenv()

# Module-level cached client — avoids paying connection-pool setup on every
# create_provider() call (audit M2). Lazily initialized so importing this
# module doesn't require an API key.
_client: Optional[OpenAI] = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _client


class OpenAIProvider:
    """OpenAI provider using Responses API (GPT-5.x)."""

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

        # Responses API `input` expects either a plain string OR a list of
        # input items (messages, function-calls, reasoning, etc.). When the
        # caller hands us a list of content blocks, we must wrap them in a
        # user-message item — passing bare {"type":"input_text",...} items at
        # the top level is rejected with `Invalid value: 'input_text'.`.
        if isinstance(content, list):
            user_input: Any = [
                {"role": "user", "content": self._format(content)}
            ]
        else:
            user_input = content

        kwargs = {
            "model": self.model,
            "instructions": system_prompt,
            "input": user_input,
        }
        if model_params:
            kwargs.update(model_params)

        # Use with_raw_response so we can read rate-limit headers off the
        # underlying HTTP response (audit H7). The previous `_raw_response`
        # attribute access was a no-op — that attribute doesn't exist on the
        # parsed Pydantic response, so the rate limiter never saw any data.
        raw = self._client.responses.with_raw_response.create(**kwargs)
        self._rate_limiter.update_from_headers(self.model, dict(raw.headers))
        response = raw.parse()
        return response.output_text

    def _format(self, content: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Convert content blocks to OpenAI Responses API content-item shape.

        Returns the *inner* content list that lives inside a message item —
        e.g. ``[{"type": "input_text", "text": "..."}, {"type": "input_image",
        "image_url": "..."}]``. The wrapping ``{"role": "user", "content":
        [...]}`` is added by ``generate()``.

        Note: ``image_url`` is a plain string in the Responses API, not the
        nested object the Chat Completions API uses (audit H5).
        """
        result = []
        for block in content:
            if block.get("type") == "input_text":
                result.append({"type": "input_text", "text": block["text"]})
            elif block.get("type") == "input_image":
                result.append(
                    {"type": "input_image", "image_url": block["image_url"]}
                )
        return result
