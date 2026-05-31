# Frontend Unit Tests

## 📋 Overview

Vitest + React Testing Library tests for shared components, the `useAppInfo` hook, and `src/lib/` helpers. Architecture-level tests live one directory over in [`../architecture/README.md`](../architecture/README.md).

## ▶️ Running

    docker compose run --rm frontend-tests

Or, inside the dev container:

    npm test                       # all tests (unit + architecture)
    npx vitest run tests/unit      # unit only, single run
    npx vitest tests/unit          # unit, watch mode

## 🧪 Test Cases (Core Functionality)

| Area                                      | Description                                                                                          |
| ----------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `FileUpload` component                    | Default + custom hint render; selected file name + size shown; file-input change + drop fire `onFileSelect`; `accept` passes through |
| `ProgressBar` component                   | Width is proportional; renders message + `current/total` label                                        |
| `ExtractionSettingsPanel` component       | Depth + include-images + DPI controls render; depth options labeled `0 (Whole Document)` / `1 (Chapters)` / `2 (Subchapters)`; toggle checkbox hides DPI slider; control changes fire the right callbacks with numeric values |
| `ModelSettingsPanel` component            | Provider/model controls render (no depth slider); provider change resets `model` + `modelParams` to the new provider's first model default; model change and `Reset to Default` re-stringify the current model default |
| `DownloadBookButton` component            | Renders `null` when `file` is null; trigger + dropdown options appear once a file is set; `Original Format` writes the in-memory File via Blob URL with no `fetch` call; `as JSON` POSTs to `/api/extract/content` honoring the page's depth/include-images/DPI |
| `ProcessingPanel` component               | ProgressBar appears the moment `isProcessing` flips on (with a "Processing your document…" default); switches to live `progress.message` once an SSE event arrives; section-errors banner only appears after `isProcessing` flips off; banner copy mirrors the `sectionErrorLabel` prop (singular vs plural noun); cancelled banner replaces the section-errors banner when `progress.status === "cancelled"` and includes "partial result below" only when a result was attached |
| `ResultViewer` component                  | Default Download button; dropdown opens with `as Markdown`; `as JSON` only when `resultSection` is provided; clicking each option triggers a `.md` / `.json` download (the JSON is the single doc-title-rooted tree, not an array) |
| `useAppInfo` hook                         | Synchronous defaults on first render; falls back to defaults when `/api/info` rejects; updates state when fetch resolves |
| `useGenerationJob` hook                   | Cold start captures `job_id` from the first event and persists `{ jobId, baseFilename }` to `learnify.${kind}.activeJob`; per-section error messages are collected (summary + quizzes prefixes); `cancelJob` calls the API and the cancelled SSE event populates the partial `resultSection` tree; mount-time reconnect calls `reconnectToJob` with the stored id; reconnect 404 clears storage; terminal events clear storage |
| `extensionsToAccept` / `extensionsToHint` | Comma-join for the input `accept` attribute; "A, B, or C" / "A or B" / "A" / "" hint copy            |
| `parseSSE` (`lib/sse.ts`)                 | Yields one `ProgressUpdate` per `data:` line; ignores comments + non-data lines                       |
| `downloadExtractedJson` (`lib/`)          | POSTs to `/api/extract/content` with multipart form data; downloads the JSON response with the original basename + `.json` |
| Model catalog defaults (`lib/types/models.ts`) | Every model has provider + default params; `gpt-5.5` uses high/high; other OpenAI models use medium/medium; OpenAI defaults nest under `reasoning.effort` and `text.verbosity`; Anthropic carries `temperature` |

## 🧪 Test Cases (Edge Cases)

| Case                                       | Expected Behavior                                            |
| ------------------------------------------ | ------------------------------------------------------------ |
| `ProgressBar` `total === 0`                | Width clamps to `0%` (no division-by-zero)                   |
| `ProgressBar` `current > total`            | Width clamps to `100%` (regression guard for SSE drift)      |
| `ModelSettingsPanel` invalid `modelParams` JSON | Inline `Invalid JSON` text shown                         |
| `ModelSettingsPanel` valid `modelParams` JSON   | No error text                                            |
| `DownloadBookButton` click outside dropdown     | Dropdown closes                                          |
| `ResultViewer` no `resultSection`               | `as JSON` hidden                                         |
| `ResultViewer` click outside dropdown           | Dropdown closes                                          |
| `parseSSE` event split mid-chunk           | Buffers across chunks, emits one full event                  |
| `parseSSE` empty stream                    | Yields nothing                                                |
| `parseSSE` response with no body           | Throws `"No response body"`                                   |
| `downloadExtractedJson` filename            | Strips the original extension and replaces with `.json`      |
| `downloadExtractedJson` cleanup            | Revokes the object URL after triggering the download         |

## 🧪 Test Setup

`tests/unit/_setup.ts` registers `URL.createObjectURL`/`revokeObjectURL` polyfills (jsdom doesn't ship them) and runs `cleanup()` in `afterEach`. `vitest.config.mts` aliases `@/` to `src/` and uses jsdom for `tests/unit/**`, node for `tests/architecture/**`.
