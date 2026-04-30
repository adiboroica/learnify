# AI Chunking

Shared helpers for chunking content before AI calls and formatting the AI's per-section response into a heading-leveled markdown block.

## 📋 Overview

Tools that drive AI calls per document section (currently `summarizer` and `quiz_generator`) all face the same three questions: does this section's content exceed the model's effective input limit? If so, how do I split it? And once the AI returns, how do I wrap its output as a section in the final document?

This lib answers those three questions in one place so the two tool implementations don't drift.

## 🔧 API

| Function              | Description                                                                                  |
| --------------------- | -------------------------------------------------------------------------------------------- |
| `format_ai_response`  | Wraps an AI-generated markdown string with a section title (with depth-emoji), strips any redundant single-wrapper heading the AI added at the top, and auto-normalises the body's heading depth so the AI's actual top-level lands one level below the section title |
| `needs_chunking`      | `True` if `(prompt + content)` would exceed the model's effective input limit                |
| `chunk_content`       | Splits content into chunks that each fit within the effective limit minus `CHUNKING_BUFFER_TOKENS` |
| `CHUNKING_BUFFER_TOKENS` | Token buffer reserved per chunk (currently `100`) — keeps each call under the limit even with prompt + content + overhead |

## 🔗 Dependencies

- `libs/ai_client` — for `estimate_tokens`, `split_content`, `get_effective_limit`
- `libs/markdown_formatter` — for `format_section_title`, `shift_headings`
- No dependency on `tools` or `app`
