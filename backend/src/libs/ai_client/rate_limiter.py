"""Rate limiter — self-throttles based on provider response headers."""

import asyncio
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# Order matters: longer units first so `ms` wins over `m` followed by `s`.
# Sub-millisecond units are accepted but contribute zero — we don't need that
# resolution for throttling, and clamping them avoids float-precision noise.
_DURATION_RE = re.compile(r"(\d+(?:\.\d+)?)(ns|µs|us|ms|s|m|h)")
_UNIT_SECONDS = {
    "ns": 0.0,
    "µs": 0.0,
    "us": 0.0,
    "ms": 0.001,
    "s": 1.0,
    "m": 60.0,
    "h": 3600.0,
}
_DEFAULT_RESET_FALLBACK_SECONDS = 1.0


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

        Rate-limit metadata is advisory bookkeeping for *future* calls — the
        AI response that produced these headers has already been received.
        Any parse failure here is therefore swallowed and logged; the caller
        keeps its successful response. Without this, a single malformed
        header (e.g. an unexpected duration unit) silently nukes the user's
        in-flight summary or quiz generation.
        """
        try:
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
        except Exception as exc:
            logger.warning(
                "Failed to parse rate-limit headers for %s (%s: %s); ignoring",
                model, type(exc).__name__, exc,
            )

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
        - Go-style duration like "6m0s", "30s", "100ms", "7.91s" (OpenAI)

        On any parse failure, returns `time.time() + 1.0` — a conservative
        default that throttles briefly without claiming knowledge we don't
        have.
        """
        from datetime import datetime

        # Duration path — only chosen when we see at least one supported unit
        # and no ISO-8601 date marker. Picking by unit presence avoids false
        # positives like "ms" appearing inside a hypothetical timezone name.
        if "T" not in reset_value and _DURATION_RE.search(reset_value):
            try:
                return time.time() + _parse_duration_seconds(reset_value)
            except ValueError:
                return time.time() + _DEFAULT_RESET_FALLBACK_SECONDS

        # ISO 8601 path
        try:
            dt = datetime.fromisoformat(reset_value.replace("Z", "+00:00"))
            return dt.timestamp()
        except ValueError:
            return time.time() + _DEFAULT_RESET_FALLBACK_SECONDS


def _parse_duration_seconds(value: str) -> float:
    """Parse a Go-style duration string into seconds.

    Recognises `ns`, `µs`/`us`, `ms`, `s`, `m`, `h`. Multiple components
    accumulate (e.g. `1h2m3s` → 3723). Sub-millisecond units contribute
    zero. Raises `ValueError` if no recognised unit appears at all — the
    caller decides what to do with that.
    """
    total = 0.0
    matched_any = False
    for match in _DURATION_RE.finditer(value):
        matched_any = True
        total += float(match.group(1)) * _UNIT_SECONDS[match.group(2)]
    if not matched_any:
        raise ValueError(f"unrecognised duration format: {value!r}")
    return total
