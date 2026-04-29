# AI Chunking Tests

## 📋 Overview

Tests for chunking decisions and per-section response wrapping shared by summarizer and quiz_generator.

## ▶️ Running

    pytest tests/unit/libs/ai_chunking

## 🧪 Test Cases (Core Functionality)

| Area                   | Description                                                                                                |
| ---------------------- | ---------------------------------------------------------------------------------------------------------- |
| `CHUNKING_BUFFER_TOKENS` | Constant pinned at 100 — stable contract for downstream tools                                            |
| `format_ai_response`   | Combines section-title heading with the AI body; shifts AI headings by `level + 1` so they nest correctly  |
| `format_ai_response` cap | Heading shift caps at H6, never produces `#######`                                                       |
| `needs_chunking`       | Returns True when `prompt + content > effective limit`, False at or under the limit                       |
| `chunk_content`        | Subtracts `prompt_tokens + CHUNKING_BUFFER_TOKENS` from the effective limit before delegating to `split_content` |

## 🧪 Test Cases (Edge Cases)

| Case                                  | Expected Behavior                                            |
| ------------------------------------- | ------------------------------------------------------------ |
| Empty AI text in `format_ai_response` | Returns the section title only — no body, no error           |
| `prompt + content` exactly at limit   | `needs_chunking` returns False (strictly greater triggers it) |
| `chunk_content` with zero prompt cost | Buffer subtraction still applied; result mirrors `split_content` output |
