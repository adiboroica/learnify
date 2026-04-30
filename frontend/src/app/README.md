# App

Next.js App Router pages — one directory per route under `src/app/`.

## 📋 Overview

The app layer is the only place that owns user-visible flow. Pages combine shared components and hooks to drive a request, render the result, and handle cancel / refresh / leave-page semantics. Most page-level state is forwarded to the [`useGenerationJob`](../hooks/use-generation-job.ts) hook (for the AI generate pages) or held inline (for the simpler extract pages).

## 📄 Pages

| Page             | Route                | Notes                                                                                                                                              |
| ---------------- | -------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Home             | `/`                  | Landing — feature cards + supported-format callout. No client logic.                                                                               |
| Extract Content  | `/extract/content`   | Upload a document, download the parsed structure as a nested JSON tree. Synchronous — no SSE, no job lifecycle.                                    |
| Extract Images   | `/extract/images`    | Upload a document, download the images as a ZIP. Synchronous.                                                                                      |
| Generate Summary | `/generate/summary`  | Upload + AI summarize. Owns the run via `useGenerationJob("summary")`: cold start, SSE progress, partial-on-cancel, refresh-safe via persisted job id. Page-local prompt presets in `generate/summary/prompts/` (`bullets.md`, `story.md`, plus a Custom textarea). |
| Generate Quizzes | `/generate/quizzes`  | Same shape as Generate Summary, with `useGenerationJob("quizzes")`. Page-local prompts in `generate/quizzes/prompts/` (`mcq.md` + Custom).          |

## 🏗️ Design

- **Page-local prompts** — each generate page keeps its `prompts.ts` and `prompts/*.md` template files inside its own route folder. Prompts are user-facing copy, not infrastructure, so they live next to the page that consumes them rather than in `src/lib/`.
- **One hook owns the run** — the generate pages don't manage SSE state directly. They call `useGenerationJob(kind)` and render its returned state; cancel + refresh-survival come for free.
- **Cancel replaces Generate** — while `job.isProcessing` is true, the Generate button is replaced with a red `Cancel` button. Section-error and `cancelled` banners are surfaced by [`<ProcessingPanel>`](../components/processing-panel.tsx) once the run finishes.
- **No cross-page imports** — `src/app/<X>/` never imports from `src/app/<Y>/`. Pages share via [`src/components/`](../components) and [`src/hooks/`](../hooks). Enforced by `dependency-cruiser`.

## 🔗 Dependencies

- Imports from `src/components/`, `src/hooks/`, and `src/lib/`.
- Never imports from another page (`src/app/<other>/...`).
- Page-local `prompts/` directories are private to the page that owns them.
