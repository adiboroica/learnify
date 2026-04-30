# AI Client

Unified abstraction over AI providers (OpenAI, Anthropic) with token management.

## 📋 Overview

The AI client provides a single interface for calling different AI models regardless of provider. It handles provider-specific formatting, token counting, and content splitting when input exceeds a model's context window. Tools call the AI client without knowing which provider is behind the model.

## 🤖 Supported Providers

| Provider  | API       | Models                                       |
| --------- | --------- | -------------------------------------------- |
| OpenAI    | Responses | GPT-5.5, GPT-5.4, GPT-5.4 Mini, GPT-5.4 Nano |
| Anthropic | Messages  | Haiku 4.5, Sonnet 4.6, Opus 4.6              |

## 📥 Input

| Parameter      | Description                                                         |
| -------------- | ------------------------------------------------------------------- |
| Model          | Model identifier — determines which provider to use                 |
| System prompt  | System prompt string                                                |
| Content        | Text string or list of content blocks (`input_text`, `input_image`) |
| `model_params` | Provider-specific parameters (e.g., `{"temperature": 0.7}`)         |

## 📤 Output

A string — the model's generated response.

## 🔧 Token Management

The AI client provides **primitives** for token management. It does not decide chunking strategy — that's the caller's responsibility (e.g., summarizer uses map-reduce, quiz generator uses map-only).

| Primitive             | Description                                                                                                 |
| --------------------- | ----------------------------------------------------------------------------------------------------------- |
| `estimate_tokens`     | Count tokens in text or multimodal content for a given model                                                |
| `split_content`       | Split content blocks into chunks that fit within a token limit. Images are never split; text blocks can be. |
| `get_effective_limit` | Returns the effective input limit based on model capabilities and current rate limits                       |

The effective input limit for a request is:

    available_input = min(context_window, remaining_tpm) - max_output_tokens

Where:
- `context_window` and `max_output_tokens` come from the [Model Registry](#-model-registry)
- `remaining_tpm` comes from rate limit response headers

## 📊 Model Registry

Model capabilities (context window, max output tokens) come from two sources:

| Provider  | Source                                                                                                      |
| --------- | ----------------------------------------------------------------------------------------------------------- |
| Anthropic | Queried dynamically from `/v1/models` at startup and cached. Falls back to `models.json` if unavailable.    |
| OpenAI    | Loaded from `models.json` (OpenAI doesn't expose this via API)                                              |

All providers have entries in `models.json` as a baseline. Anthropic entries get overwritten by the dynamic query when available. The rest of the app doesn't know or care which source the data came from.

## ⏱️ Rate Limiting

Both providers return rate limit info in response headers (remaining tokens, reset time). The AI client handles two aspects:

| Aspect                  | Owner     | Description                                                     |
| ----------------------- | --------- | --------------------------------------------------------------- |
| Throttling between requests | AI client | Self-throttles automatically — delays calls when near the limit |
| Chunk size decisions    | Caller    | Uses `get_effective_limit` to size chunks based on current TPM  |

Callers never have to think about waiting — they just call `generate()` and the AI client handles the timing. But they do use rate limit info to decide how to chunk content, since TPM can be lower than the model's context window on lower tiers.

No hardcoded rate limits or tier configuration needed.

Rate-limit header parsing is deliberately fault-tolerant: a regex-based duration parser handles every Go-duration shape OpenAI emits (`100ms`, `7.91s`, `1h2m3s`, sub-millisecond units), and `update_from_headers` swallows any parse failure with a warning log. The bookkeeping is advisory metadata for the *next* call — a malformed header must never propagate to the caller and lose the AI response that just succeeded.

## ❌ Error Handling

The AI client relies on the provider SDKs' built-in retry logic for transient errors (429, 500, network timeouts). Errors that persist after SDK retries are raised to the caller — the AI client does not add its own retry layer.

## 🏗️ Design

- **Protocol-based** — each provider implements a common protocol (duck typing). A factory function maps model identifiers to the correct provider.
- **Content format** — the AI client expects content blocks in provider format (`input_text`, `input_image`). The orchestrator is responsible for converting tool-native types (`text`, `image`) before calling the AI client.
- **Model params** — the AI client forwards `model_params` to the underlying provider without interpretation. Each provider applies the params it supports and ignores the rest.

## ➕ Adding a New Provider

1. Create a new provider module that implements the protocol (`generate`, `context_window`, `max_output_tokens`)
2. Add model-to-provider mappings in the model registry
3. Add token estimation logic if the provider uses a different tokenizer
4. Add tests under `tests/unit/libs/ai_client/`

## 🔗 Dependencies

- External SDKs: `openai`, `anthropic`, `tiktoken`, `httpx`
- No dependency on `tools` or `app`
