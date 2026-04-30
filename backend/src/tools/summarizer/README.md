# Summarizer

Generates AI-powered summaries from document sections.

## 📋 Overview

The summarizer takes a list of sections (text + images) and produces a summary for each one using an AI model. For sections that exceed the model's context window, it uses a map-reduce strategy: summarize each chunk independently, then combine the partial summaries into a coherent whole.

## 📥 Input

| Parameter      | Default | Description                                                       |
| -------------- | ------- | ----------------------------------------------------------------- |
| Sections       | —       | List of sections with content blocks                              |
| Model          | —       | AI model identifier (e.g., `gpt-5.4`, `claude-sonnet-4-6-latest`) |
| `prompt`       | —       | System prompt for the AI model                                    |
| `model_params` | `{}`    | Provider-specific parameters (e.g., `{"temperature": 0.7}`)       |

## 📤 Output

Two parallel forms are produced:

- A **markdown string** — all section summaries concatenated. Each section is prefixed with a heading at the correct level with a numbered emoji (e.g., `## 1️⃣ Chapter 1`). Any sub-headings the AI creates are shifted to the correct depth in the document hierarchy. Used for the in-browser display.
- A **flat list of `ResultSection` records** (`{level, title, content}`) — one per input section, with `content` being the raw AI output (no emoji prefix, no heading shift). Used for structured JSON export. The orchestrator nests this flat list into a tree, then wraps the tree under a `level=0` doc-title root before exposing it to the API consumer as the singular `result_section` field.

Progress updates are yielded during processing. Each update includes `current` and `total` counters (e.g., 3/12) so the caller can track exactly where processing stands.

| Status       | Description                                                                                  |
| ------------ | -------------------------------------------------------------------------------------------- |
| `started`    | Processing begins, reports total section count                                               |
| `processing` | Current section being summarized (e.g., 3/12)                                                |
| `chunking`   | Section was split into chunks (map phase)                                                    |
| `reducing`   | Chunk summaries being combined (reduce phase)                                                |
| `complete`   | Full result ready                                                                            |
| `cancelled`  | Run cancelled by the user; `result` + `result_sections` carry whatever sections had finished |
| `error`      | Something went wrong                                                                         |

## 🏗️ Design

- **Map-reduce for large sections** — when a section's content exceeds the model's context window, the summarizer splits it into chunks, summarizes each chunk independently (map), then combines the partial summaries into a coherent whole (reduce).
- **Prompt ownership** — the summarizer receives a prompt string and does not manage prompt templates. Default prompt options (bullets, story, etc.) are stored in the frontend. The summarizer just executes whatever prompt it's given.
- **Heading formatting** — the code controls heading levels, not the AI. Section titles get a numbered emoji (1️⃣, 2️⃣, etc.) at the correct markdown heading depth. AI sub-headings are shifted to fit the document hierarchy. Prompts instruct the AI to use `#` as its top-level heading. Heading helpers live in `libs/markdown_formatter`.

## 🔗 Dependencies

- `libs/ai_client` — for AI model calls and token estimation
- `libs/ai_chunking` — chunking decision (`needs_chunking`, `chunk_content`) and per-section response wrapping (`format_ai_response`)
- `libs/markdown_formatter` — for section title and heading-shift helpers
- No dependency on other tools
