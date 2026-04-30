"""Unit tests for the rate limiter."""

import time
from unittest.mock import patch

import pytest

from libs.ai_client.rate_limiter import RateLimiter


class TestUpdateFromHeaders:
    def test_openai_headers(self):
        rl = RateLimiter()
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "50000",
            "x-ratelimit-limit-tokens": "200000",
            "x-ratelimit-reset-tokens": "30s",
        })
        assert rl.get_remaining_tokens("gpt-5.4") == 50000

    def test_anthropic_headers(self):
        rl = RateLimiter()
        rl.update_from_headers("claude-sonnet-4-6-latest", {
            "anthropic-ratelimit-tokens-remaining": "30000",
            "anthropic-ratelimit-tokens-limit": "100000",
            "anthropic-ratelimit-tokens-reset": "2026-04-06T12:00:00Z",
        })
        assert rl.get_remaining_tokens("claude-sonnet-4-6-latest") == 30000

    def test_unknown_model_returns_none(self):
        rl = RateLimiter()
        assert rl.get_remaining_tokens("unknown") is None

    def test_no_headers_no_crash(self):
        rl = RateLimiter()
        rl.update_from_headers("gpt-5.4", {})
        assert rl.get_remaining_tokens("gpt-5.4") is None

    def test_swallows_parse_errors_for_ms_reset(self):
        # Regression: OpenAI emits `100ms` for sub-second resets. The
        # original char-by-char parser blew up on the trailing `s` after
        # `m` consumed the digits. The successful AI response that
        # produced these headers must not be lost — bookkeeping is
        # advisory.
        rl = RateLimiter()
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "50000",
            "x-ratelimit-limit-tokens": "200000",
            "x-ratelimit-reset-tokens": "100ms",
        })
        # The new parser handles `100ms` directly — remaining tokens
        # are recorded as expected.
        assert rl.get_remaining_tokens("gpt-5.4") == 50000

    def test_swallows_int_parse_errors(self):
        # If a provider ever sends a non-numeric `remaining-tokens`
        # (a future regression / unknown-state sentinel), bookkeeping
        # silently drops it rather than killing the in-flight call.
        rl = RateLimiter()
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "unknown",
            "x-ratelimit-limit-tokens": "200000",
        })
        assert rl.get_remaining_tokens("gpt-5.4") is None

    def test_swallows_unknown_duration_format(self):
        # Garbage reset value must not propagate.
        rl = RateLimiter()
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "50000",
            "x-ratelimit-limit-tokens": "200000",
            "x-ratelimit-reset-tokens": "completely-unrecognised",
        })
        assert rl.get_remaining_tokens("gpt-5.4") == 50000


class TestShouldThrottle:
    def test_no_state_no_throttle(self):
        rl = RateLimiter()
        assert rl.should_throttle("gpt-5.4") is False

    def test_throttles_when_below_threshold(self):
        rl = RateLimiter(threshold_fraction=0.1)
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "5000",
            "x-ratelimit-limit-tokens": "200000",
        })
        assert rl.should_throttle("gpt-5.4") is True

    def test_no_throttle_when_above_threshold(self):
        rl = RateLimiter(threshold_fraction=0.1)
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "100000",
            "x-ratelimit-limit-tokens": "200000",
        })
        assert rl.should_throttle("gpt-5.4") is False

    def test_throttles_at_zero_remaining(self):
        rl = RateLimiter()
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "0",
            "x-ratelimit-limit-tokens": "200000",
        })
        assert rl.should_throttle("gpt-5.4") is True

    def test_zero_remaining_no_limit_still_throttles(self):
        rl = RateLimiter()
        rl._states["gpt-5.4"] = type("S", (), {"remaining_tokens": 0, "reset_time": None})()
        assert rl.should_throttle("gpt-5.4") is True


class TestGetWaitSeconds:
    def test_no_throttle_returns_zero(self):
        rl = RateLimiter()
        assert rl.get_wait_seconds("gpt-5.4") == 0.0

    def test_returns_time_until_reset(self):
        rl = RateLimiter(threshold_fraction=0.1)
        future = time.time() + 5.0
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "0",
            "x-ratelimit-limit-tokens": "200000",
        })
        rl._states["gpt-5.4"].reset_time = future
        wait = rl.get_wait_seconds("gpt-5.4")
        assert 4.0 <= wait <= 6.0

    def test_past_reset_time_returns_zero(self):
        rl = RateLimiter(threshold_fraction=0.1)
        past = time.time() - 10.0
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "0",
            "x-ratelimit-limit-tokens": "200000",
        })
        rl._states["gpt-5.4"].reset_time = past
        assert rl.get_wait_seconds("gpt-5.4") == 0.0

    def test_default_wait_when_no_reset_time(self):
        rl = RateLimiter(threshold_fraction=0.1)
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "0",
            "x-ratelimit-limit-tokens": "200000",
        })
        rl._states["gpt-5.4"].reset_time = None
        assert rl.get_wait_seconds("gpt-5.4") == 1.0


class TestWaitIfNeeded:
    def test_no_wait_when_not_throttled(self):
        rl = RateLimiter()
        start = time.time()
        rl.wait_if_needed("gpt-5.4")
        elapsed = time.time() - start
        assert elapsed < 0.1

    @patch("libs.ai_client.rate_limiter.time.sleep")
    def test_sleeps_when_throttled(self, mock_sleep):
        rl = RateLimiter(threshold_fraction=0.1)
        rl.update_from_headers("gpt-5.4", {
            "x-ratelimit-remaining-tokens": "0",
            "x-ratelimit-limit-tokens": "200000",
        })
        rl._states["gpt-5.4"].reset_time = None  # Will use default 1.0s
        rl.wait_if_needed("gpt-5.4")
        mock_sleep.assert_called_once_with(1.0)


class TestParseResetTime:
    def test_duration_seconds(self):
        rl = RateLimiter()
        result = rl._parse_reset_time("30s")
        assert abs(result - (time.time() + 30)) < 2

    def test_duration_minutes_seconds(self):
        rl = RateLimiter()
        result = rl._parse_reset_time("1m30s")
        assert abs(result - (time.time() + 90)) < 2

    def test_duration_hours(self):
        rl = RateLimiter()
        result = rl._parse_reset_time("1h0m0s")
        assert abs(result - (time.time() + 3600)) < 2

    def test_iso_8601(self):
        rl = RateLimiter()
        result = rl._parse_reset_time("2026-04-06T12:00:00Z")
        assert result > 0  # Valid timestamp

    def test_duration_milliseconds(self):
        # Regression for the `100ms`-blows-up bug. OpenAI emits ms-resolution
        # resets when only a small slice of TPM has been consumed.
        rl = RateLimiter()
        result = rl._parse_reset_time("100ms")
        assert abs(result - (time.time() + 0.1)) < 1

    def test_duration_fractional_seconds(self):
        # OpenAI also emits decimals like `7.91s`.
        rl = RateLimiter()
        result = rl._parse_reset_time("7.91s")
        assert abs(result - (time.time() + 7.91)) < 1

    def test_duration_combined_h_m_s(self):
        rl = RateLimiter()
        result = rl._parse_reset_time("1h2m3s")
        assert abs(result - (time.time() + 3723)) < 2

    def test_duration_microseconds_collapse_to_zero(self):
        # Sub-millisecond units are accepted but contribute zero — we don't
        # need that resolution and clamping avoids float-precision noise.
        rl = RateLimiter()
        for value in ("500us", "500µs", "10ns"):
            result = rl._parse_reset_time(value)
            assert abs(result - time.time()) < 1, value

    def test_duration_garbage_falls_back(self):
        # Unrecognised duration → conservative 1-second fallback. Never raises.
        rl = RateLimiter()
        result = rl._parse_reset_time("nonsense")
        assert abs(result - (time.time() + 1.0)) < 1

    def test_iso_8601_garbage_falls_back(self):
        # Malformed ISO date → same conservative fallback.
        rl = RateLimiter()
        result = rl._parse_reset_time("2026-99-99T99:99:99Z")
        assert abs(result - (time.time() + 1.0)) < 1
