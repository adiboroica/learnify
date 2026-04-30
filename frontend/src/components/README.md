# Components

Shared business components used by the App Router pages.

## 📋 Overview

Each component owns one piece of the page UX (file upload, settings panel, progress bar, result viewer, etc.) and exposes a typed prop surface so any page can drop it in. Components stay presentational — they never call APIs themselves; they receive callbacks and render state passed by the page.

## 🧩 Components

| Component                     | File                                                | What it does                                                                                                                          |
| ----------------------------- | --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `<FileUpload>`                | [`file-upload.tsx`](file-upload.tsx)                | Dropzone with click-to-select fallback. Reports the chosen `File` via `onFileSelect`.                                                  |
| `<ExtractionSettingsPanel>`   | [`extraction-settings-panel.tsx`](extraction-settings-panel.tsx) | Depth dropdown, include-images checkbox, image-DPI slider. Collapsible disclosure on the generate pages.                  |
| `<ModelSettingsPanel>`        | [`model-settings-panel.tsx`](model-settings-panel.tsx) | Provider + model select, raw `model_params` JSON textarea, `Reset to Default` link. Collapsible disclosure.                          |
| `<DownloadBookButton>`        | [`download-book-button.tsx`](download-book-button.tsx) | Download the source as either the original file bytes or the parsed JSON (re-runs `/api/extract/content` with the page's settings).  |
| `<ProgressBar>`               | [`progress-bar.tsx`](progress-bar.tsx)              | Bar + `current/total` label + live progress message. Width clamped to `[0%, 100%]` against SSE drift.                                  |
| `<ProcessingPanel>`           | [`processing-panel.tsx`](processing-panel.tsx)      | Owns the in-flight UX — renders `<ProgressBar>` while processing; renders the section-errors or `cancelled` banner once the run ends. |
| `<ResultViewer>`              | [`result-viewer.tsx`](result-viewer.tsx)            | Renders the result markdown via `react-markdown` (img tags blocked) and exposes a Markdown / JSON download dropdown.                  |

## 🏗️ Design

- **No fetching inside components** — every API call lives in [`src/lib/api.ts`](../lib/api.ts) or [`src/hooks/use-generation-job.ts`](../hooks/use-generation-job.ts). Components receive data and callbacks.
- **`<ProcessingPanel>` is mode-aware** — the section-errors banner shows up only after `isProcessing` flips off; the `cancelled` banner takes precedence when `progress.status === "cancelled"`. Pages don't need to branch.
- **`<ResultViewer>` blocks `<img>`** — AI output may contain image references that could exfiltrate data via embedded URLs. The result viewer is for text summaries / quizzes, not embedded images (audit M8).
- **shadcn primitives are isolated** — the [`ui/`](ui/) sub-directory holds shadcn components only, with no business logic. See the [`ui/README.md`](ui/README.md).

## 🔗 Dependencies

- Imports from `src/lib/` (types + helpers) and `src/components/ui/` (primitives) only.
- Never imports from `src/app/`. Components must be page-agnostic.
- Never imports from `src/hooks/` either — hooks are orchestration helpers consumed by pages, not by leaf components.
