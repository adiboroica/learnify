"""Rate limiter — self-throttles based on provider response headers."""

import asyncio
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, Optional

logger = logging.getLogger(__name__)


@dataclass
class RateLimitState:
    """Current rate limit state for a model."""

    remaining_tokens: Optional[int] = None
    reset_time: Optional[float] = None  # Unix timestamp


class RateLimiter:
    """Tracks rate limits per model and throttles when near the limit.

    Provider header updates run from worker threads (asyncio.to_thread); read
    paths run on the event loop. A lock guards the mutable state so concurrent
    updates from multiple AI calls can't tear the dicts (audit M10).
    """

    def __init__(self, threshold_fraction: float = 0.1):
        """
        Args:
            threshold_fraction: Throttle when remaining tokens drop below
                this fraction of the limit (e.g., 0.1 = 10%).
        """
        self._states: Dict[str, RateLimitState] = {}
        self._threshold_fraction = threshold_fraction
        self._limits: Dict[str, int] = {}  # Total TPM limit per model
        self._lock = threading.Lock()

    def update_from_headers(self, model: str, headers: dict) -> None:
        """Update rate limit state from API response headers.

        Handles both OpenAI and Anthropic header formats. Lock-guarded so
        parallel header updates from multiple worker threads can't tear the
        per-model state.
        """
        with self._lock:
            state = self._states.setdefault(model, RateLimitState())

            # OpenAI headers
            if "x-ratelimit-remaining-tokens" in headers:
                state.remaining_tokens = int(headers["x-ratelimit-remaining-tokens"])
                if "x-ratelimit-limit-tokens" in headers:
                    self._limits[model] = int(headers["x-ratelimit-limit-tokens"])
                reset = headers.get("x-ratelimit-reset-tokens")
                if reset:
                    state.reset_time = self._parse_reset_time(reset)

            # Anthropic headers
            elif "anthropic-ratelimit-tokens-remaining" in headers:
                state.remaining_tokens = int(headers["anthropic-ratelimit-tokens-remaining"])
                if "anthropic-ratelimit-tokens-limit" in headers:
                    self._limits[model] = int(headers["anthropic-ratelimit-tokens-limit"])
                reset = headers.get("anthropic-ratelimit-tokens-reset")
                if reset:
                    state.reset_time = self._parse_reset_time(reset)

    def get_remaining_tokens(self, model: str) -> Optional[int]:
        """Get remaining tokens for a model, or None if unknown."""
        with self._lock:
            state = self._states.get(model)
            if state is None:
                return None
            return state.remaining_tokens

    def should_throttle(self, model: str) -> bool:
        """Check if we should delay before the next request."""
        with self._lock:
            state = self._states.get(model)
            if state is None or state.remaining_tokens is None:
                return False

            limit = self._limits.get(model)
            if limit is None:
                return state.remaining_tokens == 0

            threshold = int(limit * self._threshold_fraction)
            return state.remaining_tokens <= threshold

    def get_wait_seconds(self, model: str) -> float:
        """Get seconds to wait before next request. Returns 0 if no wait needed."""
        if not self.should_throttle(model):
            return 0.0

        with self._lock:
            state = self._states.get(model)
            reset_time = state.reset_time if state else None

        if reset_time:
            wait = reset_time - time.time()
            return max(0.0, wait)

        # Default wait if we don't know the reset time
        return 1.0

    def wait_if_needed(self, model: str) -> None:
        """Block synchronously if throttling is needed."""
        wait = self.get_wait_seconds(model)
        if wait > 0:
            logger.info(f"Rate limit throttle: waiting {wait:.1f}s for {model}")
            time.sleep(wait)

    @staticmethod
    def _parse_reset_time(reset_value: str) -> float:
        """Parse reset time from header value.

        Handles both formats:
        - ISO 8601 datetime (Anthropic)
        - Duration like "6m0s", "30s" (OpenAI)
        """
        # Try as duration (e.g., "6m0s", "30s", "1m30s")
        if any(c in reset_value for c in ("m", "s", "h")) and "T" not in reset_value:
            seconds = 0.0
            current = ""
            for c in reset_value:
                if c == "h":
                    seconds += float(current) * 3600
                    current = ""
                elif c == "m":
                    seconds += float(current) * 60
                    current = ""
                elif c == "s":
                    seconds += float(current)
                    current = ""
                else:
                    current += c
            return time.time() + seconds

        # Try as ISO 8601
        from datetime import datetime, timezone

        try:
            dt = datetime.fromisoformat(reset_value.replace("Z", "+00:00"))
            return dt.timestamp()
        except ValueError:
            return time.time() + 1.0
