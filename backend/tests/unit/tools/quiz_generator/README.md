# Quiz Generator Tests

## 📋 Overview

Tests for AI-powered quiz generation, including single-pass and map-only chunking flows.

## ▶️ Running

    pytest tests/unit/tools/quiz_generator

## 🧪 Test Cases (Core Functionality)

| Area                     | Description                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Single-pass              | Section within context window produces a quiz in one AI call                                                                             |
| Map-only chunking        | Large section is split, quiz generated per chunk, results concatenated                                                                   |
| Progress updates         | Correct status events yielded in order with current/total counters                                                                       |
| Prompt pass-through      | Provided prompt is forwarded to the AI client as system prompt                                                                           |
| Model params             | `model_params` dict is forwarded to the AI client unchanged                                                                              |
| Output format            | Each section quiz is prefixed with its title as a heading                                                                                |
| Summary as input         | Accepts previously generated summaries as section content                                                                                |
| Per-section error message | When a section fails, the SSE event surfaces the exception type *and* the section title — same shape as the summarizer                  |
| `result_sections` output | Final 'complete' update carries flat per-section list with raw AI content, levels preserved, error sentinel for failed sections          |

## 🧪 Test Cases (Edge Cases)

| Case                                  | Expected behavior                                        |
| ------------------------------------- | -------------------------------------------------------- |
| Empty section list                    | Returns immediately with empty result                    |
| Empty section list (result_sections)  | Yields an empty `result_sections` list — not None        |
| Section with no content               | Produces a quiz noting no content available              |
| AI call fails for one section         | Error reported for that section, other sections continue |
| AI call fails for all sections        | All sections report errors, no crash                     |
| Single section                        | Works like single-pass, no chunking needed               |
| Very large section (many chunks)      | Map phase handles all chunks, results concatenated       |
| Cancellation mid-flight               | Generator yields a final `cancelled` event with `current=N`, `total=M`, and the partial `result` + `result_sections` that finished before the cancel landed; CancelledError re-raises |
