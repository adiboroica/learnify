# Integration Tests — API

## 📋 Overview

Tests the API endpoints end-to-end using HTTP requests against the running FastAPI app.

## ▶️ Running

    pytest tests/integration/api

## 🧪 Test Cases (Core Functionality)

| Area                            | Description                                                                                                              |
| ------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `/api/info`                              | Returns supported file types per feature; `extract_content` covers all formats, `extract_images` excludes Markdown |
| `/api/health`                            | Returns OK                                                                                                          |
| `/api/extract/content`                   | Upload a Markdown document; verify nested response shape (children populated by hierarchy) and `max_depth` splits   |
| `/api/extract/content` `include_images=false`     | Verify only text blocks emitted                                                                            |
| `/api/extract/content` block-type values          | API content blocks use framework-neutral type names (`text`, `image`); the AI-client conversion to OpenAI's `input_text`/`input_image` happens only inside the orchestrator |
| Frontmatter metadata                     | YAML frontmatter `title` / `author` extracted into the `metadata` block                                             |
| Section level range                      | Every emitted `section.level` is between 1 and 6 inclusive                                                          |
| Flat document                            | A doc without headings still returns `children: []` (not missing) at every leaf                                     |
| Depth-2 splitting                        | `max_depth=2` splits chapters and sub-chapters; deeper headings collapse into the leaf                              |
| `/api/generate/summary`                  | SSE stream — final `complete` event carries `result` (markdown leading with `# Title`) and `result_section` (single doc-title-rooted tree)                |
| `/api/generate/quizzes`                  | SSE stream — final `complete` event carries `result` (markdown leading with `# Title`) and `result_section` (single doc-title-rooted tree)                |
| Doc title — frontmatter wins             | When YAML frontmatter carries a `title`, it appears as the markdown's `# Title` and as `result_section.title` (root, `level=0`)                          |
| Doc title — author present               | Frontmatter `author` renders as `*by Author*` in the markdown and on the doc-root's `content` field                                                       |
| Doc title — filename fallback            | No frontmatter title → markdown leads with `# <filename-stem>` and the doc-root carries the same                                                          |
| `/api/generate/summary` first event      | Carries the server-assigned `job_id` so the frontend can wire reconnect/cancel; subsequent events omit it (covered by `TestJobEndpoints::test_summary_first_event_carries_job_id`) |
| `/api/jobs/{id}/events` replay           | Reconnecting after a job has finished replays the same status sequence; first replayed event still carries `job_id` |
| `/api/jobs/{id}/events` 404              | Unknown / TTL-evicted job returns 404 — frontend uses this to drop its localStorage entry                           |
| `/api/jobs/{id}/cancel` 404              | Unknown / already-finished job returns 404 with a clear message                                                     |
| `/api/extract/images`                    | Upload a PDF/EPUB/MOBI; ZIP response with extracted images                                                          |

## 🧪 Test Cases (Edge Cases)

| Case                                          | Expected behavior                                            |
| --------------------------------------------- | ------------------------------------------------------------ |
| Unsupported file type                         | 400 with clear error                                          |
| Empty file                                    | 400 with clear error                                          |
| Markdown without headings                     | Treated as a single flat section, no error                   |
| Missing file                                  | 422 (FastAPI validation error)                                |
| Missing required form field (`model`/`prompt`)| 422 (FastAPI validation error)                                |
| Invalid `model` ID                            | 400 with available models listed                              |
| Invalid JSON in `model_params`                | 400 with parse-error message                                  |
| `max_depth` out of range (`< 0` or `> 6`)     | 400 with a clear range message                                |
| `image_dpi` out of range (`< 72` or `> 600`)  | 400 with a clear range message                                |
| Upload exceeds `MAX_UPLOAD_BYTES` (100 MB)    | 413 ("File too large") — guards against OOM (audit H8)        |

## 🏗️ Setup

Tests use `httpx.AsyncClient` with FastAPI's `TestClient`. AI calls are mocked to avoid hitting real APIs during integration tests.
