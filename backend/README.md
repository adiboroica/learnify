# Backend

Python monolith serving all document processing and AI features via a REST API.

## 📋 Overview

The backend is a single FastAPI application that handles document extraction, AI-powered summarization, quiz generation, and image extraction. It exposes a REST API consumed by the frontend, with SSE streaming for long-running AI operations.

## 📌 Prerequisites

- [Docker](https://www.docker.com/) and Docker Compose
- An API key from [OpenAI](https://platform.openai.com/) or [Anthropic](https://console.anthropic.com/)

## 🚀 Getting Started

Two setup paths — VS Code dev container for local development, or Docker for the full stack.

### Dev Container (recommended)

Open the `backend/` folder in VS Code and click "Reopen in Container". Dependencies are installed automatically.

Once inside the container:

    uvicorn app.main:app --reload --port 8000

The API is available at `http://localhost:8000` inside the dev container.

### Docker

From the project root:

    docker compose up backend

The API is available at `http://localhost:8080` (mapped from container port 8000).

For a hot-reload dev environment (mounts source from the host, runs uvicorn with `--reload`):

    docker compose -f docker-compose.yml -f docker-compose.dev.yml up backend

## 🐳 Dockerfile

The Dockerfile uses multi-stage builds:

| Target | Purpose                                  |
| ------ | ---------------------------------------- |
| `base` | Runtime dependencies only                |
| `dev`  | Adds `pytest`, `import-linter` (dev + tests) |
| `prod` | Lean production image with uvicorn       |

## 🔌 API Endpoints

See the [root README](../README.md#-api-endpoints) for the full endpoint list. For request/response shapes see [`src/app/schemas/README.md`](src/app/schemas/README.md); for SSE event payloads and routing internals see [`src/app/api/README.md`](src/app/api/README.md).

## 🧪 Testing

Tests run in Docker using the `dev` target:

    docker compose run --rm backend-tests

    # By category
    docker compose run --rm backend-tests tests/unit
    docker compose run --rm backend-tests tests/integration
    docker compose run --rm backend-tests tests/architecture

Or inside the dev container:

    pytest
    pytest tests/unit

## 🔒 Dependency audit

Check for known CVEs in Python dependencies via [`pip-audit`](https://pypi.org/project/pip-audit/) (installed as part of `dev` extras):

    docker compose run --rm backend-tests pip-audit

Treat any non-dev advisory as a release blocker.

## 🏗️ Architecture

The backend is organized into three top-level concerns:

| Layer   | Purpose                                                                                      |
| ------- | -------------------------------------------------------------------------------------------- |
| `tools` | Independent processing modules (file processor, summarizer, quiz generator, image extractor) |
| `libs`  | Shared infrastructure used by tools (AI client)                                              |
| `app`   | API routes, orchestrator, and schemas — wires tools and libs together                        |

**Dependency rule:** `app` depends on `tools` and `libs`. Tools and libs never depend on `app`. Tools do not depend on each other. This is enforced by architecture tests.

## 📂 Sub-Module Documentation

- [`src/app/README.md`](src/app/README.md) — API routes, orchestrator, schemas (the only place tools and libs compose).
- [`src/tools/README.md`](src/tools/README.md) — independent processing modules (file processor, summarizer, quiz generator, image extractor).
- [`src/libs/README.md`](src/libs/README.md) — shared infrastructure libs (`ai_client`, `ai_chunking`, `markdown_formatter`).
- [`tests/README.md`](tests/README.md) — unit, integration, and architecture test layout.

