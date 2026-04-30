# Orchestrator Tests

## 📋 Overview

Tests for data conversion between tools and pipeline composition.

## ▶️ Running

    pytest tests/unit/app/orchestrator

## 🧪 Test Cases (Core Functionality)

| Area                        | Description                                                                                                                                                       |
| --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Content block conversion    | Tool types (`text`, `image`) carry through to API responses unchanged; for AI-client calls they are mapped to OpenAI Responses API names (`input_text`, `input_image`) |
| File processor → API        | File processor output correctly mapped to API response schema                                                                                                     |
| File processor → Summarizer | File processor output correctly adapted to summarizer input                                                                                                       |
| File processor → Quiz       | File processor output correctly adapted to quiz generator input                                                                                                   |
| Summaries → Quiz            | Summarizer output correctly adapted to quiz generator input                                                                                                       |
| Pipeline ordering           | Each pipeline calls tools in the correct order                                                                                                                    |
| Progress forwarding         | Progress updates from tools are yielded through to the API layer                                                                                                  |
| Tree builder                | `build_tree` builds a forest from a flat list of items with a `level` attribute (handles empty input, single item, level jumps, multiple roots, deep nesting)     |
| Flat → nested conversion    | `file_sections_to_response` and `tool_result_sections_to_api` produce nested trees with `children` populated from level hierarchy                                 |
| `JobStore` lifecycle        | Subscribers receive replayed buffered events; multiple subscribers each get the full sequence; unsubscribing one doesn't disturb the others; cancel marks status, in-flight unknown-job cancel returns False, already-terminal cancel returns False; runtime exceptions bubble to a synthesized `error` event with type name; TTL sweeper drops finished jobs only when no subscribers attached |

## 🧪 Test Cases (Edge Cases)

| Case                           | Expected behavior                                        |
| ------------------------------ | -------------------------------------------------------- |
| File processor fails           | Pipeline stops, error propagated to caller               |
| Summarizer fails mid-pipeline  | Error reported, file processor work not lost             |
| Empty sections from extraction | Downstream tool receives empty input, handles gracefully |
| Content blocks with no images  | Conversion skips image handling, no errors               |
| Content blocks with no text    | Conversion skips text handling, no errors                |
