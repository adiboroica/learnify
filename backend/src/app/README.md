# App

The application layer — API routes, orchestrator, and schemas that wire tools and libs together.

## 📋 Overview

The app layer is the only part of the backend that knows about all tools and libs. It exposes the REST API, handles request/response serialization, and uses the orchestrator to coordinate tools and convert data between them.

## 📂 Sub-Module Documentation

- [`api/README.md`](api/README.md) — FastAPI route handlers per endpoint.
- [`orchestrator/README.md`](orchestrator/README.md) — pipeline composition + the in-memory `JobStore` that runs SSE generations as detached tasks (the only place where tools are wired together).
- [`schemas/README.md`](schemas/README.md) — response and SSE event payload Pydantic models.

## 📐 Dependency Direction

- `app` **depends on** `tools` and `libs`
- `tools` and `libs` **never depend on** `app`

This ensures tools remain independent and reusable. The app layer is the only place where tools are composed together.
