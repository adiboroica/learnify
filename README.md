# Learnify

AI-powered toolkit that transforms documents into learning materials — summaries, quizzes, and more.

> See [screenshots](README.screenshots.md) for a visual overview of the app.

## 📋 Overview

Learnify splits a document into sections using its own structure — the TOC for PDF / EPUB / MOBI, headings for Markdown — and then processes each section independently. That gives you a per-section summary or quiz instead of one monolithic answer over the whole book, and lets the tool stream progress as each section finishes.

## ✨ Features

| Feature           | Description                                                                                                   |
| ----------------- | ------------------------------------------------------------------------------------------------------------- |
| Extract Content   | Parse any supported document into structured JSON with metadata, chapters, and content blocks (text + images) |
| Extract Images    | Pull all images from a document and download them as a ZIP archive                                            |
| Generate Summary  | Generate summaries in multiple styles (bullet points, narrative, custom prompts)                              |
| Generate Quizzes  | Create multiple-choice quizzes from chapters or from previously generated summaries                           |

## 📌 Prerequisites

- [Docker](https://www.docker.com/) and Docker Compose
- An API key from [OpenAI](https://platform.openai.com/) or [Anthropic](https://console.anthropic.com/)

## 🚀 Getting Started

1. Configure your API keys:

       cp .env.example .env
       # Edit .env with your API keys

2. Start the services:

       docker compose up

   For a hot-reload dev environment (mounts source from the host, switches to dev image stages):

       docker compose -f docker-compose.yml -f docker-compose.dev.yml up

3. Open the app at `http://localhost:3000`

## 🔌 API Endpoints

All endpoints are served by the backend at `http://localhost:8080`.

| Method | Endpoint                       | Description                                                                                        |
| ------ | ------------------------------ | -------------------------------------------------------------------------------------------------- |
| `POST` | `/api/extract/content`         | Upload a document and get structured JSON (metadata + sections)                                    |
| `POST` | `/api/extract/images`          | Extract all images from a document as a ZIP archive                                                |
| `POST` | `/api/generate/summary`        | Upload a document and summarize it (SSE stream with progress; first event carries `job_id`)        |
| `POST` | `/api/generate/quizzes`        | Upload a document and generate quizzes (SSE stream with progress; first event carries `job_id`)    |
| `GET`  | `/api/jobs/{job_id}/events`    | Reconnect to an in-flight (or recently finished) job's SSE stream — replays buffered events first  |
| `POST` | `/api/jobs/{job_id}/cancel`    | Request cancellation of an in-flight job; the cancelled event with partial result flows over SSE   |
| `GET`  | `/api/info`                    | Supported file types per feature                                                                   |
| `GET`  | `/api/health`                  | Health check                                                                                       |

## ⚙️ Environment Variables

| Variable                | Required     | Description                                                                                            |
| ----------------------- | ------------ | ------------------------------------------------------------------------------------------------------ |
| `OPENAI_API_KEY`        | One of these | OpenAI API key                                                                                         |
| `ANTHROPIC_API_KEY`     | One of these | Anthropic API key                                                                                      |
| `LEARNIFY_CORS_ORIGINS` | No           | Comma-separated list of allowed CORS origins. Defaults to `*` (open). Set explicitly for prod deploys. |

## 🤖 Supported AI Models

| Provider  | Models                                       |
| --------- | -------------------------------------------- |
| OpenAI    | GPT-5.5, GPT-5.4, GPT-5.4 Mini, GPT-5.4 Nano |
| Anthropic | Haiku 4.5, Sonnet 4.6, Opus 4.6              |

## 📄 Supported Document Formats

| Format   | Requirements                                   |
| -------- | ---------------------------------------------- |
| PDF      | Must have a Table of Contents                  |
| EPUB     | Must have proper structure                     |
| MOBI     | Must have a Table of Contents                  |
| Markdown | Must use heading formatting (`#`, `##`, `###`) |

## 📂 Sub-Module Documentation

- [`backend/README.md`](backend/README.md) — FastAPI service: extraction, summarization, quiz generation, image extraction.
- [`frontend/README.md`](frontend/README.md) — Next.js web app and pages.
- [`README.screenshots.md`](README.screenshots.md) — visual tour of each page.

## 🛠️ Tech Stack

| Component  | Technology                       |
| ---------- | -------------------------------- |
| Backend    | Python, FastAPI                  |
| Frontend   | Next.js, shadcn/ui, Tailwind CSS |
| AI         | OpenAI API, Anthropic API        |
| Deployment | Docker, Docker Compose           |
