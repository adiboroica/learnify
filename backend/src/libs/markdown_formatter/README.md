# Markdown Formatter

Heading formatting utilities for AI-generated markdown.

## 📋 Overview

Shared helpers for shaping AI output into a coherent markdown document: building numbered section titles at the correct heading depth, and shifting AI-generated sub-headings to fit the overall document hierarchy. Used by any tool that emits markdown section-by-section (summarizer, quiz_generator).

## 🔧 API

| Function               | Description                                                                                          |
| ---------------------- | ---------------------------------------------------------------------------------------------------- |
| `format_section_title` | Build a section title like `## 1️⃣ Chapter 1` from a raw title and depth level                       |
| `shift_headings`       | Shift every markdown heading in a string by N levels — accepts negative offsets, clamped to the `[1, 6]` range so it never produces zero-hash "headings" or `#######` |

## 🏗️ Design

- **Bidirectional shift** — `shift_headings` accepts positive *or* negative offsets, clamping at h1 / h6. Negative offsets matter because `libs/ai_chunking.format_ai_response` computes the shift dynamically (target depth − AI's actual minimum heading depth) instead of using a fixed `section_level + 1`, so the value can be negative when the AI overshoots.
- **Stdlib-only** — the module imports only `re`, keeping it trivially reusable with no new transitive dependencies

## 🔗 Dependencies

- None beyond stdlib (`re`)
- No dependency on tools, app, or other libs
