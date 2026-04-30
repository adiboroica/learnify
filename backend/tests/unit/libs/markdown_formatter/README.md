# Markdown Formatter Tests

## 📋 Overview

Tests for heading-level formatting utilities — section title building and heading-depth shifting.

## ▶️ Running

    pytest tests/unit/libs/markdown_formatter

## 🧪 Test Cases (Core Functionality)

| Area              | Description                                                            |
| ----------------- | ---------------------------------------------------------------------- |
| Title formatting  | `format_section_title` emits correct hashes + emoji for levels 1–6     |
| Heading shift     | `shift_headings` offsets every `#` heading by N levels — positive *or* negative offsets, used by `format_ai_response` to land the AI's actual top-level at the right depth |
| Multiple headings | Shift applied consistently across a document with mixed heading depths |

## 🧪 Test Cases (Edge Cases)

| Case                        | Expected behavior                              |
| --------------------------- | ---------------------------------------------- |
| Level beyond 6              | No emoji rendered; hashes still grow           |
| Shift caps at h6            | `#####` + offset 5 → `######`, never `#######` |
| Already-h6 heading          | Stays `######` regardless of offset            |
| Negative offset             | `### x` + offset −1 → `## x` — the AI-output normalisation path relies on shrinking depth as well as growing it |
| Negative offset clamps at h1 | A large negative shift never produces zero-hash "headings"; floor is `#`                  |
| No headings in input        | Input returned unchanged                       |
| Non-heading `#` (e.g. `C#`) | Preserved — regex anchored to start-of-line    |
| Empty string                | Returns empty string                           |
