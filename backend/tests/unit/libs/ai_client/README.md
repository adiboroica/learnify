# AI Client Tests

## 📋 Overview

Tests for the AI provider abstraction, token management, model registry, and rate limiting.

## ▶️ Running

    pytest tests/unit/libs/ai_client

## 🧪 Test Cases (Core Functionality)

| Area                | Description                                                                            |
| ------------------- | -------------------------------------------------------------------------------------- |
| Provider resolution | Model ID maps to the correct provider                                                  |
| Token estimation    | Accurate counts for text, images, and multimodal content                               |
| Content splitting   | Text blocks split correctly; images never split                                        |
| Effective limit     | `get_effective_limit` returns `min(context_window, remaining_tpm) - max_output_tokens` |
| Model params        | Pass-through dict forwarded to provider unchanged                                      |
| Self-throttling     | Delays next call when rate limit headers indicate low remaining tokens                 |
| Model registry      | Loads from `models.json`; Anthropic entries overwritten by dynamic query               |
| Generate call       | Correct provider called with correct content format                                    |
| Duration parser robustness | `_parse_reset_time` handles every Go-duration shape OpenAI emits: `100ms` (millisecond resolution — regression for the "could not convert string to float: ''" bug), `7.91s` (fractional), `1h2m3s` (combined), and sub-millisecond units (`ns`, `µs`, `us`) which collapse to zero. Garbage durations and malformed ISO timestamps fall back to `time.time() + 1.0` instead of raising. |

## 🧪 Test Cases (Edge Cases)

| Case                               | Expected behavior                                 |
| ---------------------------------- | ------------------------------------------------- |
| Unknown model ID                   | Raises a clear error with available models listed |
| Rate limit headers missing         | No throttling, no crash                           |
| Rate limit headers malformed       | `update_from_headers` swallows the parse error and logs a warning — bookkeeping is advisory, so a successful AI response is never lost. Covered for both unparseable durations and non-numeric `remaining-tokens`. |
| Anthropic `/v1/models` unavailable | Falls back to `models.json` entries               |
| `models.json` missing or malformed | Raises a clear error at startup                   |
| Image exceeds token limit alone    | Gets its own chunk                                |
| Zero remaining TPM                 | Waits until reset time before next call           |
| Empty content                      | Returns zero tokens, no splitting needed          |
| Unsupported model params           | Provider ignores them, no error                   |
