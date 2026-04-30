# AI Chunking Tests

## 📋 Overview

Tests for chunking decisions and per-section response wrapping shared by summarizer and quiz_generator.

## ▶️ Running

    pytest tests/unit/libs/ai_chunking

## 🧪 Test Cases (Core Functionality)

| Area                   | Description                                                                                                |
| ---------------------- | ---------------------------------------------------------------------------------------------------------- |
| `CHUNKING_BUFFER_TOKENS` | Constant pinned at 100 — stable contract for downstream tools                                            |
| `format_ai_response` — wrapper-strip | Strips a single redundant top-of-document wrapper heading the AI tends to add ("Summary of the Text" etc.) — recognised when the first heading is the only one at its depth (regression for the `## containing single ###` orphan bug) |
| `format_ai_response` — wrapper kept  | Keeps the heading when multiple top-level siblings exist (false-positive guard)                            |
| `format_ai_response` — auto-normalise | After any wrapper-strip, shifts the AI's actual minimum heading depth to land at `level + 2` (one deeper than the section title), regardless of whether the AI emitted `#`, `##`, or deeper                       |
| `format_ai_response` cap | Heading shift caps at H6, never produces `#######`                                                       |
| `needs_chunking`       | Returns True when `prompt + content > effective limit`, False at or under the limit                       |
| `chunk_content`        | Subtracts `prompt_tokens + CHUNKING_BUFFER_TOKENS` from the effective limit before delegating to `split_content` |

## 🧪 Test Cases (Edge Cases)

| Case                                  | Expected Behavior                                            |
| ------------------------------------- | ------------------------------------------------------------ |
| Empty AI text in `format_ai_response` | Returns the section title only — no body, no error           |
| AI emits only the wrapper heading     | Wrapper stripped, body becomes empty — section title is the only output |
| Plain prose (no headings)             | No strip, no shift — body returned unchanged under the section title |
| `prompt + content` exactly at limit   | `needs_chunking` returns False (strictly greater triggers it) |
| `chunk_content` with zero prompt cost | Buffer subtraction still applied; result mirrors `split_content` output |
