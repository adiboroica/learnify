# Quiz Generator

Generates AI-powered quizzes from document sections or summaries.

## 📋 Overview

The quiz generator takes a list of sections (text + images) and produces quiz questions for each one using an AI model. For sections that exceed the model's context window, it uses a map-only strategy: generate a quiz for each chunk independently, then concatenate the results. Unlike the summarizer, there is no reduce phase — quiz questions from different chunks don't need to be merged.

## 📥 Input

| Parameter      | Default | Description                                                       |
| -------------- | ------- | ----------------------------------------------------------------- |
| Sections       | —       | List of sections with content blocks                              |
| Model          | —       | AI model identifier (e.g., `gpt-5.4`, `claude-sonnet-4-6-latest`) |
| `prompt`       | —       | System prompt for the AI model                                    |
| `model_params` | `{}`    | Provider-specific parameters (e.g., `{"temperature": 0.7}`)      |

Sections can come from the file processor's output (raw document content) or from previously generated summaries.

## 📤 Output

Two parallel forms are produced:

- A **markdown string** — all section quizzes concatenated. Each section is prefixed with a heading at the correct level with a numbered emoji (e.g., `## 1️⃣ Chapter 1`). Any sub-headings the AI creates are shifted to the correct depth in the document hierarchy. Used for the in-browser display.
- A **flat list of `ResultSection` records** (`{level, title, content}`) — one per input section, with `content` being the raw AI output. Used for structured JSON export. The orchestrator nests this flat list into a tree, then wraps the tree under a `level=0` doc-title root before exposing it to the API consumer as the singular `result_section` field.

Progress updates are yielded during processing. Each update includes `current` and `total` counters (e.g., 3/12) so the caller can track exactly where processing stands.

| Status       | Description                                                                                  |
| ------------ | -------------------------------------------------------------------------------------------- |
| `started`    | Processing begins, reports total section count                                               |
| `processing` | Current section being processed (e.g., 3/12)                                                 |
| `chunking`   | Section was split into chunks                                                                |
| `complete`   | Full result ready                                                                            |
| `cancelled`  | Run cancelled by the user; `result` + `result_sections` carry whatever sections had finished |
| `error`      | Something went wrong                                                                         |

## 🏗️ Design

- **Map-only for large sections** — when a section exceeds the context window, the quiz generator splits it into chunks and generates a quiz for each chunk independently. The chunk quizzes are concatenated; no reduce step is needed since quiz questions are self-contained.
- **Prompt ownership** — same as the summarizer. The quiz generator receives a prompt string and does not manage prompt templates. Default prompt options (MCQ, etc.) are stored in the frontend.
- **Heading formatting** — same as the summarizer. Section titles get numbered emojis, AI sub-headings are shifted to the correct depth. Shared via `libs/markdown_formatter`.

## 🔗 Dependencies

- `libs/ai_client` — for AI model calls and token estimation
- `libs/ai_chunking` — chunking decision (`needs_chunking`, `chunk_content`) and per-section response wrapping (`format_ai_response`)
- `libs/markdown_formatter` — for section title and heading-shift helpers
- No dependency on other tools
