# Tools

Independent processing modules that each handle a specific document transformation.

## 📋 Overview

Each tool is a self-contained module with its own models, logic, and tests. Tools do not depend on each other and do not depend on the `app` layer. This independence is enforced by architecture tests.

## 🔧 Available Tools

| Tool              | Description                                                  |
| ----------------- | ------------------------------------------------------------ |
| `file_processor`  | Parses documents into structured sections with text + images |
| `summarizer`      | Generates AI-powered summaries from sections                 |
| `quiz_generator`  | Creates AI-powered quizzes from sections or summaries        |
| `image_extractor` | Extracts all images from a document as an archive            |

## 📐 Independence Rules

- Tools **must not** import from each other
- Tools **must not** import from `app`
- Tools **may** import from `libs` (e.g., `ai_client`)
- Each tool defines its own input/output types

## ➕ Adding a New Tool

1. Create a new directory under `tools/` with its own module structure
2. Define input/output types within the module
3. Add an adapter in `app/orchestrator/` to wire it to the API
4. Add architecture tests to enforce the independence rules
5. Add unit tests under `tests/unit/tools/`

## 📂 Sub-Module Documentation

- [`file_processor/README.md`](file_processor/README.md) — parses documents into structured sections with text + images.
- [`summarizer/README.md`](summarizer/README.md) — AI-powered summarization (map-reduce for large sections).
- [`quiz_generator/README.md`](quiz_generator/README.md) — AI-powered quiz generation (map-only chunking).
- [`image_extractor/README.md`](image_extractor/README.md) — pulls every image into a ZIP archive.
