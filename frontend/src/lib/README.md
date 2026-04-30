# Lib

Framework-agnostic helpers — API client, SSE parser, wire types, download helpers, `cn()`.

## 📋 Overview

The `lib/` layer is the closest thing to "shared utilities" in this codebase. Modules here have **no React imports** — they are usable from hooks, components, pages, server-side, or test code, and that purity is enforced by [`tests/architecture/purity.test.ts`](../../tests/architecture/purity.test.ts).

## 📄 Modules

| File                                          | Exports                                                                                                                          |
| --------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| [`api.ts`](api.ts)                            | `fetchInfo`, `extractDocument`, `extractImages`, `streamProcess`, `reconnectToJob`, `cancelJob`. The full client surface — REST + SSE. |
| [`sse.ts`](sse.ts)                            | `parseSSE` — async iterator that yields one `ProgressUpdate` per `data: {...}` line, buffering across chunks.                    |
| [`types.ts`](types.ts)                        | Wire types — `ContentBlock`, `Section`, `ResultSection`, `ProgressUpdate` (incl. `cancelled` status + `job_id`), `ExtractResponse`, `AIProvider`, `MODELS_BY_PROVIDER`, `DEFAULT_MODEL_PARAMS`. The single source of truth for anything the backend emits. |
| [`download-json.ts`](download-json.ts)        | `downloadExtractedJson` — POSTs to `/api/extract/content` and triggers a browser download with the original basename + `.json`. |
| [`utils.ts`](utils.ts)                        | `cn()` — `clsx` + `tailwind-merge` wrapper used by every shadcn primitive.                                                       |

## 🏗️ Design

- **No React** — `src/lib/**/*.ts(x)` may not import from `react` or `react-dom`. Locks in framework-agnostic intent so the same helpers can run server-side or in tests without a DOM. Statement-level rule, enforced.
- **`types.ts` is a leaf** — it must not import from anywhere else under `src/`. It's the inward-most module.
- **`streamProcess` returns a handle** — `{ response: Promise<Response>, abort: () => void }` instead of yielding events directly, so pages can wire the abort to a Cancel button and consume the body via `parseSSE` on their own schedule.
- **`reconnectToJob` is symmetric with `streamProcess`** — same handle shape, same SSE parsing on the other end. The frontend treats reconnection as just another way to obtain the same response.

## 🔗 Dependencies

- Imports from external packages only (`clsx`, `tailwind-merge`).
- Never imports from `src/app/`, `src/components/`, or `src/hooks/`. Enforced by `dependency-cruiser`.
- Never imports `react` / `react-dom` (purity rule).
