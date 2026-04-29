# Orchestrator

Coordinates tools and converts data between their inputs and outputs.

## 📋 Overview

The orchestrator is the glue between the API layer and the tools. It translates API requests into tool calls, adapts data formats between tools, and chains tools together when needed. It is the only place where tools are composed.

## 🔄 Data Conversions

Tools use neutral content block types (`text`, `image`). The public API uses the same neutral names. The AI client expects OpenAI Responses-API types (`input_text`, `input_image`). The orchestrator handles the AI-client mapping at the boundary.

| From                                  | To                                                   | When                                                                |
| ------------------------------------- | ---------------------------------------------------- | ------------------------------------------------------------------- |
| File processor output                 | API response (JSON)                                  | Returning extracted sections to the frontend (block types stay `text`/`image`) |
| File processor output                 | Summarizer input                                     | Summarize pipeline                                                  |
| File processor output                 | Quiz generator input                                 | Quiz pipeline                                                       |
| Tool content blocks (`text`, `image`) | AI-client blocks (`input_text`, `input_image`)       | Only on the AI-call path — `file_sections_to_ai_input` in `converters.py` |
| Flat sections (document order)        | Nested tree (parent.children populated)              | Before serving `/api/extract/content`, and SSE `result_sections` for summary/quizzes — see `tree_builder.build_tree()` |

## 🔗 Pipelines

| Pipeline       | Steps                                                  |
| -------------- | ------------------------------------------------------ |
| Extract        | File → File processor → JSON response                  |
| Summarize      | File → File processor → Summarizer → SSE response      |
| Quiz           | File → File processor → Quiz generator → SSE response  |
| Extract images | File → Image extractor → ZIP response                  |

## 🏗️ Design

- **One-way dependency** — the orchestrator depends on tools and libs; tools and libs never depend on the orchestrator
- **Pipelines are functions** — each pipeline is a plain function that takes an API request and yields results (or progress updates for SSE)
- **Explicit conversion** — data conversion between tools is explicit; no implicit type coercion

## 🔗 Dependencies

- `tools/*` — composed into pipelines (file_processor, summarizer, quiz_generator, image_extractor)
- `app/schemas` — API response shapes for extract, summarize, quiz, and image pipelines
