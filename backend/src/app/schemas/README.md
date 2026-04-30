# Schemas

API-level Pydantic models for requests, responses, and SSE events.

## 📋 Overview

Schemas define the data contracts between the frontend and the backend. They handle validation, serialization, and documentation (FastAPI auto-generates OpenAPI docs from these). Schemas live here in the app layer — not in tools — because they are API concerns.

## 📦 Schema Groups

| Group   | Purpose                                                                                                                                                                                  |
| ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Common  | Shared response types: content blocks, `SectionSchema`, `ResultSection`, `ProgressUpdate`. The complete-event payload's `result_section` field is a single doc-title-rooted `ResultSection` tree (not a list) so the JSON download mirrors the markdown's leading title without a redundant array wrapper. |
| Extract | Response shape for `/api/extract/content`: `ExtractResponse`, `DocumentMetadata`, `FileSectionResponse`                                                                                  |

## 🏗️ Design

- **Single source of truth** — schemas define API types once; no duplication across services
- **Tools define their own types** — tools use internal dataclasses; the orchestrator converts between tool types and API schemas
- **Multipart for file uploads** — all file upload endpoints accept multipart form data with parameters alongside the file

## 🔗 Dependencies

- `pydantic` — model definitions and validation
- No dependency on `tools`, `libs`, or other `app` sub-modules
