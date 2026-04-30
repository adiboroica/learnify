# Summarizer Tests

## 📋 Overview

Tests for AI-powered summarization, including single-pass and map-reduce flows.

## ▶️ Running

    pytest tests/unit/tools/summarizer

## 🧪 Test Cases (Core Functionality)

| Area                     | Description                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Single-pass              | Section within context window produces a summary in one AI call                                                                          |
| Map-reduce               | Large section is split, each chunk summarized, then combined                                                                             |
| Progress updates         | Correct status events yielded in order with current/total counters                                                                       |
| Prompt pass-through      | Provided prompt is forwarded to the AI client as system prompt                                                                           |
| Model params             | `model_params` dict is forwarded to the AI client unchanged                                                                              |
| Output format            | Each section summary is prefixed with its title as a heading                                                                             |
| Per-section error message | When a section fails, the SSE event surfaces the exception type *and* the section title (regression for the opaque `could not convert string to float: ''` complaint where every section reported the same cryptic line) |
| `result_sections` output | Final 'complete' update carries flat per-section list with raw AI content, levels preserved, error sentinel for failed sections          |

## 🧪 Test Cases (Edge Cases)

| Case                                  | Expected behavior                                        |
| ------------------------------------- | -------------------------------------------------------- |
| Empty section list                    | Returns immediately with empty result                    |
| Empty section list (result_sections)  | Yields an empty `result_sections` list — not None        |
| Section with no content               | Produces a summary noting no content available           |
| AI call fails for one section         | Error reported for that section, other sections continue |
| AI call fails for all sections        | All sections report errors, no crash                     |
| Single section                        | No reduce phase needed, works like single-pass           |
| Very large section (many chunks)      | Map phase handles all chunks, reduce combines them all   |
| Cancellation mid-flight               | Generator yields a final `cancelled` event with `current=N`, `total=M`, and the partial `result` + `result_sections` that finished before the cancel landed; CancelledError re-raises so surrounding tasks are properly cancelled |
