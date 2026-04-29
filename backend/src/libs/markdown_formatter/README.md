# Markdown Formatter

Heading formatting utilities for AI-generated markdown.

## 📋 Overview

Shared helpers for shaping AI output into a coherent markdown document: building numbered section titles at the correct heading depth, and shifting AI-generated sub-headings to fit the overall document hierarchy. Used by any tool that emits markdown section-by-section (summarizer, quiz_generator).

## 🔧 API

| Function               | Description                                                                                          |
| ---------------------- | ---------------------------------------------------------------------------------------------------- |
| `format_section_title` | Build a section title like `## 1️⃣ Chapter 1` from a raw title and depth level                       |
| `shift_headings`       | Shift every markdown heading in a string by N levels (caps at `h6`) — used to nest AI output cleanly |

## 🏗️ Design

- **AI emits `#` top-level** — prompts instruct the AI to use `#` as its top-level heading; callers use `shift_headings(ai_output, section_level + 1)` to place it at the right depth in the final document
- **Stdlib-only** — the module imports only `re`, keeping it trivially reusable with no new transitive dependencies

## 🔗 Dependencies

- None beyond stdlib (`re`)
- No dependency on tools, app, or other libs
