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
| Flat sections (document order)        | Doc-title-rooted tree (one `level=0` root with chapters under `children`) | Before serving `/api/extract/content`, and SSE `result_section` for summary/quizzes — `tree_builder.build_tree()` nests the per-chapter forest, then the orchestrator wraps it in the metadata-titled root |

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

## 🧰 JobStore

`jobs.py` runs SSE generations as detached `asyncio.Task`s with a per-job replay buffer + live broadcast queue. This decouples the run from the originating HTTP request — refresh, navigate-away, or close-tab keeps the work going. Subscribers (the original POST and any later `GET /api/jobs/{id}/events` reconnect) see buffered events first then a live tail. Cancellation calls `task.cancel()`; the per-tool service catches `asyncio.CancelledError`, yields a final `cancelled` event with whatever sections finished, then re-raises. A background TTL sweeper drops finished jobs after an hour so a long-running process can't leak.

## 🔗 Dependencies

- `tools/*` — composed into pipelines (file_processor, summarizer, quiz_generator, image_extractor)
- `app/schemas` — API response shapes for extract, summarize, quiz, and image pipelines
