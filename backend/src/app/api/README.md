# API

FastAPI route handlers that expose the backend's functionality over HTTP.

## 📋 Overview

The API layer is a thin wrapper — it validates requests, calls the orchestrator, and returns responses. It does not contain business logic. Long-running operations (summarization, quiz generation) stream progress updates via Server-Sent Events (SSE).

## 🔌 Endpoints

| Method | Endpoint                       | Response Type | Description                                                                                |
| ------ | ------------------------------ | ------------- | ------------------------------------------------------------------------------------------ |
| `POST` | `/api/extract/content`         | JSON          | Upload a document, get structured sections back                                            |
| `POST` | `/api/extract/images`          | ZIP file      | Extract all images from a document                                                         |
| `POST` | `/api/generate/summary`        | SSE stream    | Upload a document and summarize it; first event carries `job_id`                           |
| `POST` | `/api/generate/quizzes`        | SSE stream    | Upload a document and generate quizzes; first event carries `job_id`                       |
| `GET`  | `/api/jobs/{job_id}/events`    | SSE stream    | Reconnect to an in-flight or recently finished job — replays buffered events then streams live |
| `POST` | `/api/jobs/{job_id}/cancel`    | JSON          | Request cancellation; the `cancelled` event with partial result flows over the SSE stream  |
| `GET`  | `/api/info`                    | JSON          | Supported file types per feature                                                           |
| `GET`  | `/api/health`                  | JSON          | Health check                                                                               |

## 📡 SSE Streaming

The `/api/generate/summary` and `/api/generate/quizzes` endpoints return a stream of Server-Sent Events. Each event is a JSON object with a `status` field:

| Status       | Description                                                                                  |
| ------------ | -------------------------------------------------------------------------------------------- |
| `started`    | Processing begins, reports total section count. First event carries `job_id`.                |
| `processing` | Current section being processed (e.g., 3/12)                                                 |
| `chunking`   | Section was split into chunks                                                                |
| `reducing`   | Chunk results being combined (summarizer only)                                               |
| `complete`   | Full result ready                                                                            |
| `cancelled`  | Run cancelled by the user; `result` and `result_sections` carry the partial work that finished |
| `error`      | Something went wrong                                                                         |

The `complete` event payload carries two parallel result forms:

| Field            | Shape                                                                         | Purpose                                              |
| ---------------- | ----------------------------------------------------------------------------- | ---------------------------------------------------- |
| `result`         | Markdown string with the document title at the top                            | In-browser display                                   |
| `result_section` | Single `{level: 0, title, content, children[]}` doc-title-rooted tree         | Structured JSON download / programmatic consumption  |

The doc-title root carries the document title (from extracted metadata, falling back to the filename stem) and an optional `*by Author*` line in `content`; the chapters live in `children`. The `/api/extract/content` response shape uses the same single-root tree model.

## 🏗️ Design

- **Thin routes** — processing is delegated to the orchestrator; routes only wire request parsing to a pipeline and serialize the result
- **Tool imports limited to metadata** — routes import from `tools/*` only for metadata helpers like `get_supported_extensions`; all document processing goes through `app/orchestrator`
- **Form-based validation** — request fields are validated by FastAPI's `Form()` coercion in `routes.py`. Response shapes and SSE event payloads are defined as Pydantic schemas in `app/schemas/`.
- **Multipart uploads** — file uploads use FastAPI's `UploadFile`
- **SSE streaming** — long-running operations use `StreamingResponse` with the `text/event-stream` media type

## 🔗 Dependencies

- `app/orchestrator` — pipelines that coordinate tools
- `app/schemas` — Pydantic request/response types
- `tools/file_processor`, `tools/image_extractor` — metadata helpers (`get_supported_extensions`) only
- `fastapi` — routing, multipart handling, streaming responses
