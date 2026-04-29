# Architecture Tests

`import-linter` contracts that enforce the layering rules across `app/`, `tools/`, and `libs/`. Any change that violates an import rule fails the test suite before it lands.

## 📋 Overview

Contracts live in `.importlinter` as separate `forbidden`, `independence`, or `layers` clauses, so a failure points at the exact module and import that violated the boundary. A single pytest wrapper (`dependency_test.py`) invokes `lint-imports` via subprocess so architecture checks run as part of the regular `pytest` run.

## ▶️ Running

    pytest tests/architecture

## 📐 Rules Enforced

| Rule                                            | Description                                                                                                              |
| ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| Tools don't import each other                   | `file_processor`, `summarizer`, `quiz_generator`, `image_extractor` are mutually independent                              |
| Tools don't import from `app`                   | A tool stays decoupled from API, orchestrator, and schema layers                                                         |
| Libs don't import from `app`                    | `libs/` is the lowest layer and never reaches up                                                                         |
| Libs don't import from `tools`                  | `libs/` is reusable across tools — it never depends on a specific one                                                    |
| `app.orchestrator` never imports from `app.api` | One-way dependency within `app` — orchestrator is called by API routes, never the reverse                                 |
| `app.schemas` is a leaf                         | Pydantic-only module — must not import from `app.api`, `app.orchestrator`, `tools`, or `libs`                            |
| AI SDKs confined to `libs.ai_client`            | `openai`, `anthropic`, and `tiktoken` are imported only inside `libs.ai_client`; nowhere else in the codebase            |
