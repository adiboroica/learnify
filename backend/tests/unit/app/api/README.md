# API Tests

## 📋 Overview

Tests for `app.api.sse.sse_generator` — the helper that turns an async stream of `ProgressUpdate`s into properly framed `data: …\n\n` SSE chunks. Route-level integration is in [`tests/integration/api/`](../../../integration/api/README.md).

## ▶️ Running

    pytest tests/unit/app/api

## 🧪 Test Cases (Core Functionality)

| Area                          | Description                                                                                  |
| ----------------------------- | -------------------------------------------------------------------------------------------- |
| Frame format                  | Every chunk starts with `data: ` and ends with `\n\n`; one chunk per `ProgressUpdate`        |
| JSON payload                  | The text between `data: ` and `\n\n` is valid JSON; required fields round-trip               |
| Complete event with result    | A `complete` update with `result` + a doc-title-rooted `result_section` round-trips through JSON; `children` defaults to `[]` |
| Status passthrough            | The generator forwards every status — `started`, `processing`, `chunking`, `reducing`, `complete`, `cancelled`, `error` — without filtering |

## 🧪 Test Cases (Edge Cases)

| Case                          | Expected Behavior                                                            |
| ----------------------------- | ---------------------------------------------------------------------------- |
| Optional fields are `None`    | `current` / `total` / `result` / `result_section` / `job_id` omitted from JSON (no `null` literal) |
| Empty async iterator          | Yields no chunks                                                              |
