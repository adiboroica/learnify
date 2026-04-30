# Frontend

Next.js web application for interacting with the Learnify backend.

## 📋 Overview

The frontend provides a web interface for uploading documents and running AI-powered tools (summarization, quiz generation, image extraction). It communicates with the backend via REST API and displays real-time progress through SSE.

## 📌 Prerequisites

- [Docker](https://www.docker.com/) and Docker Compose

## 🚀 Getting Started

Two supported setup paths — VS Code dev container for local hacking, or Docker for an end-to-end run.

### Dev Container (recommended)

Open the `frontend/` folder in VS Code and click "Reopen in Container". Dependencies are installed automatically.

Once inside the container:

    npm run dev

### Docker

From the project root:

    docker compose up frontend

The app is available at `http://localhost:3000`.

### Pointing at a non-default backend

`NEXT_PUBLIC_API_URL` is **inlined at Docker build time** (Next.js convention), not read from the runtime environment. Override the build arg in `docker-compose.yml`:

    frontend:
      build:
        context: ./frontend
        args:
          NEXT_PUBLIC_API_URL: https://api.example.com

Or pass it directly to `docker build`:

    docker build --build-arg NEXT_PUBLIC_API_URL=https://api.example.com ./frontend

Setting `NEXT_PUBLIC_API_URL` in `frontend.environment` after the image is built does nothing.

## 📄 Pages

| Page              | Path                  | Description                                                                                |
| ----------------- | --------------------- | ------------------------------------------------------------------------------------------ |
| Home              | `/`                   | Landing page with overview and navigation                                                  |
| Extract Content   | `/extract/content`    | Upload a document, download the parsed structure as a nested JSON tree                     |
| Extract Images    | `/extract/images`     | Upload a document, extract all images as a ZIP archive                                     |
| Generate Summary  | `/generate/summary`   | Upload a document, generate summaries (Markdown or doc-title-rooted JSON download); cancel mid-run, refresh-safe via persisted job id |
| Generate Quizzes  | `/generate/quizzes`   | Upload a document, generate quizzes (Markdown or doc-title-rooted JSON download); cancel mid-run, refresh-safe via persisted job id   |

## 🏗️ Component Organization

- **`src/components/`** — shared business components (file upload, extraction settings panel, AI model settings panel, download book button, progress bar, result viewer).
- **`src/components/ui/`** — shadcn/ui primitives only. No business logic.
- **`src/lib/`** — non-component modules: API client, SSE parser, download helpers, types, and the `cn()` className helper used by shadcn/ui.
- **`src/hooks/`** — React hooks. Imports only from `src/lib/`. `useGenerationJob` owns the lifecycle of an AI generation (cold start, refresh-survival via localStorage, cancel).
- **Page-local `prompts/`** — each generate page (`generate/summary/`, `generate/quizzes/`) keeps its own `prompts.ts` next to `prompts/*.md` template files. Not in `lib/`.

## 📂 Sub-Module Documentation

- [`src/app/README.md`](src/app/README.md) — App Router pages and the cancel/refresh contract for the generate flows.
- [`src/components/README.md`](src/components/README.md) — shared business components (uploader, panels, progress bar, result viewer).
- [`src/components/ui/README.md`](src/components/ui/README.md) — shadcn/ui primitives only; no business logic.
- [`src/hooks/README.md`](src/hooks/README.md) — `useAppInfo` and `useGenerationJob` (cold start + reconnect + cancel).
- [`src/lib/README.md`](src/lib/README.md) — framework-agnostic API client, SSE parser, wire types, download helpers.
- [`tests/unit/README.md`](tests/unit/README.md) — Vitest unit-test inventory (components, hooks, lib helpers).
- [`tests/architecture/README.md`](tests/architecture/README.md) — `dependency-cruiser` module-level rules and statement-level layer rules.

## 🧪 Testing

Two layers, both run by `npm test`:

- **Unit tests** (`tests/unit/`) — Vitest + React Testing Library for components, hooks, and lib helpers. See [`tests/unit/README.md`](tests/unit/README.md) for the area / case tables.
- **Architecture tests** (`tests/architecture/`) — `dependency-cruiser` for layer boundaries plus a Vitest file walker that forbids React imports under `lib/`. See [`tests/architecture/README.md`](tests/architecture/README.md) for the full rule list.

Run tests via:

    docker compose run --rm frontend-tests

Or, inside the dev container:

    npm test                    # all tests (unit + architecture)
    npm run test:arch           # depcruise only (faster iteration)
