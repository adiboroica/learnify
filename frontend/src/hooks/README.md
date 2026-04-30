# Hooks

Custom React hooks consumed by the App Router pages.

## 📋 Overview

Hooks own orchestration — fetching, SSE consumption, persistence, lifecycle — so pages can stay declarative. Two hooks today:

| Hook                  | File                                                | What it owns                                                                                                                                       |
| --------------------- | --------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `useAppInfo`          | [`use-app-info.ts`](use-app-info.ts)                | Loads `/api/info` once, returns the supported-types map. Synchronous defaults on first render so pages don't flash empty file pickers.             |
| `useGenerationJob`    | [`use-generation-job.ts`](use-generation-job.ts)    | Owns the full lifecycle of a single AI generation: cold start, SSE consumption, cancel, refresh-survival. Used by both Generate Summary and Generate Quizzes. |

## 🧰 `useGenerationJob` lifecycle

`useGenerationJob(kind)` returns `{ isProcessing, progress, sectionErrors, result, resultSection, baseFilename, error, jobId, startJob, cancelJob, clearOutput }` and handles four scenarios:

| Scenario          | What the hook does                                                                                                                                                                                                                                  |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Cold start        | `startJob({ file, model, prompt, ... })` calls `streamProcess`, captures `job_id` from the first SSE event, persists `{ jobId, baseFilename }` to `localStorage["learnify.${kind}.activeJob"]`, and drives state from subsequent events.            |
| Cancel            | `cancelJob()` POSTs to `/api/jobs/{id}/cancel`. The backend yields a final `cancelled` event with whatever sections finished — the hook routes that into `result` + `resultSection` and clears the storage entry on the terminal status.            |
| Refresh / leave-page | The detached server task keeps running. On next mount the hook reads the persisted job id and calls `reconnectToJob(jobId)`, which replays buffered events then tails live ones until terminal. A 404 on reconnect drops the stored entry cleanly. |
| New file picked   | Pages call `clearOutput()` to wipe stale result panes without disturbing an in-flight run (the run keeps writing into the panel as new events arrive).                                                                                              |

The page never sees `result_sections` (plural list) — the wire was renamed to `result_section` (single doc-title-rooted tree) and the hook stores it under `resultSection`.

## 🏗️ Design

- **Storage key per kind** — `learnify.summary.activeJob` and `learnify.quizzes.activeJob` are independent. Two tabs running different generate pages don't fight over the same slot.
- **Aborts free the socket, not the job** — the hook stashes the `streamProcess` / `reconnectToJob` abort callable in a ref and calls it on unmount. The detached server task survives; the next mount reconnects.
- **Section-error prefix matching is page-aware** — both `Error summarizing section …` and `Error generating quiz for section …` are recognised without the page having to tell the hook which prefix is its.

## 🔗 Dependencies

- Imports from [`src/lib/`](../lib) only (`api.ts`, `sse.ts`, `types.ts`).
- Never imports from `src/app/` or `src/components/`. Enforced by `dependency-cruiser`.
