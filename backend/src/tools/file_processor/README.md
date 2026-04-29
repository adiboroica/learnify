# File Processor

Extracts structured content from documents, returning sections with text and image content blocks.

## 📋 Overview

The file processor takes a document file (PDF, EPUB, MOBI, or Markdown) and parses it into a structured representation: metadata (title, author) and a list of sections (chapters, sub-chapters) each containing text and image content blocks.

This is the foundation for all other tools — summarization, quiz generation, and image extraction all start with the file processor's output.

## 📄 Supported Formats

| Format   | Library  |
| -------- | -------- |
| PDF      | PyMuPDF  |
| EPUB     | ebooklib |
| MOBI     | PyMuPDF  |
| Markdown | built-in |

See the [root README](../../../../README.md#-supported-document-formats) for per-format requirements (TOC requirements, heading formatting, etc.).

## 📥 Input

| Parameter        | Default | Description                                                                    |
| ---------------- | ------- | ------------------------------------------------------------------------------ |
| File bytes       | —       | The uploaded document                                                          |
| `max_depth`      | `0`     | How deep to split sections (0 = full document, 1 = chapters, 2 = sub-chapters) |
| `include_images` | `true`  | Whether to extract and embed images as base64 data URLs                        |
| `image_dpi`      | `300`   | Resolution for extracted images                                                |

## 📤 Output

- **Metadata** — Title and author (extracted from the document when available)
- **Sections** — A *flat list* of sections in document order, each with:
  - `level` — Heading depth (1 = chapter, 2 = sub-chapter, etc.)
  - `title` — Section heading text
  - `content` — *List* of content blocks, each either:
    - Text block (`text`) — The section's text content
    - Image block (`image`) — Base64-encoded image as a data URL

The list is intentionally flat — sections are produced in document order. The orchestrator nests them into a tree (using `tree_builder.build_tree`) before they reach the API.

## 🏗️ Design

- **Strategy pattern with registry** — each supported format has its own extractor strategy; the registry resolves the right strategy by file extension
- **Decorator-based registration** — extractors register themselves via `@register_extractor(".ext")` at import time
- **Neutral content blocks** — extractors emit tool-native `text` / `image` blocks; provider-specific formatting happens later in the orchestrator

## ➕ Adding a New Format

1. Create a new extractor that implements the extractor interface
2. Decorate it with `@register_extractor(".ext")` to register the file extension
3. Import it in the strategies module so the decorator runs at startup
4. Add tests under `tests/unit/tools/file_processor/`

## 🔗 Dependencies

- No dependency on other tools
- No dependency on `libs/ai_client` (pure file parsing, no AI involved)
