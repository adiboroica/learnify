# Screenshots

A visual tour of the running app.

## 📋 Overview

A walk-through of each page of the running app. Static PNGs live at `docs/screenshots/`.

## 🖼️ Current UI

Each subsection corresponds to one page of the running app, paired with a screenshot.

### Home

![Learnify home page with a four-item sidebar (Extract Content, Extract Images, Generate Summary, Generate Quizzes) and four feature cards in the main pane](docs/screenshots/01-home.png)

The landing page. A persistent left sidebar lists the four available tools, and the main pane introduces the app — _"Transform documents into learning materials — summaries, quizzes, and more."_ — followed by a card per feature with an icon, name, and one-line description, and a callout naming the supported document formats (PDF, EPUB, MOBI, Markdown).

### Extract Content

![Extract Content page with an Extraction Settings card on top (Depth dropdown, Include images checkbox, Image DPI slider at 300), a file-upload dropzone below it, and a disabled Extract Content button at the bottom](docs/screenshots/02-extract-content.png)

Parses a document into the same nested JSON tree the other tools consume internally and downloads it as a `.json` file.

What's on the page (top to bottom):

- An **Extraction Settings** card (expanded by default — these settings are the page's main control surface):
  - A `Depth` dropdown — `0 (Whole Document)`, `1 (Chapters)`, `2 (Subchapters)`, `3` … `6` — controlling how deep section splitting goes.
  - An `Include images` checkbox (default on) — embeds images as base64 data URLs in the JSON. Off keeps the JSON text-only.
  - An `Image DPI` slider (default 300) controlling rasterisation when images are included.
- A drop-zone that accepts PDF, EPUB, MOBI, and Markdown files.
- An `Extract Content` button — disabled until a file is selected (shown here in its grey, pre-upload state).

This page does not show a `Download Book` dropdown — its primary `Extract Content` button already produces JSON honoring the page's settings, so a separate dropdown would duplicate the action.

### Extract Images

![Extract Images page with an Image DPI slider at 300 on top, a file-upload dropzone (PDF, EPUB, or MOBI) below it, and a disabled Extract Images button at the bottom](docs/screenshots/03-extract-images.png)

Pulls every image out of a document and packages them as a ZIP for download.

What's on the page (top to bottom):

- A single `Image DPI` slider (default 300) controlling extraction resolution.
- A drop-zone that accepts PDF, EPUB, or MOBI (Markdown is intentionally excluded — its images are external references rather than embedded data).
- An `Extract Images` button — disabled until a file is selected (shown here in its grey, pre-upload state).

### Generate Summary

![Generate Summary page with collapsed Extraction Settings header at the top, a file-upload dropzone, a Download Book dropdown (visible after upload) with Original Format / as JSON options, a collapsed AI Model Settings header, a Prompt Style selector with Bullet Points active, and a Generate Summary button at the bottom](docs/screenshots/04-generate-summary.png)

Upload a document, choose how to summarise it, and read the result back as scannable markdown — or download it as Markdown or as a nested JSON tree of per-section summaries.

What's on the page (top to bottom):

- An **Extraction Settings** disclosure (collapsed by default) — click the header to reveal Depth / Include images / Image DPI controls.
- A drop-zone that accepts PDF, EPUB, MOBI, and Markdown files.
- A `Download Book ▾` dropdown (appears once a file is selected) for grabbing the source as either the original bytes or the parsed JSON. The `as JSON` option honors whatever Extraction Settings are currently set above.
- An **AI Model Settings** disclosure (collapsed by default) — expand to set provider, model, and a `Model Parameters (JSON)` textarea with a `Reset to Default` link that re-stringifies the provider's defaults.
- A prompt-style selector with three presets — `Bullet Points`, `Narrative`, `Custom` — wired to a read-only prompt preview that becomes editable when `Custom` is selected.
- A `Generate Summary` button. After generation, the result panel exposes a `Download` dropdown offering Markdown or JSON.

While a run is in flight, the Generate button is replaced with a red `Cancel` button that asks the backend to stop after the current section — partial sections that already finished still render and are downloadable. The page also survives refresh and tab navigation: the job runs server-side and the page reconnects to it on next mount via a persisted job id (the static screenshot above predates this UI).

### Generate Quizzes

![Generate Quizzes page with the same Extraction Settings + Upload + Download Book + AI Model Settings layout as Generate Summary; Quiz Type selector with Multiple Choice active, and a Generate Quizzes button](docs/screenshots/05-generate-quizzes.png)

The same flow as Generate Summary, aimed at quiz questions instead of summaries. Upload the same kinds of documents, configure the same Extraction Settings + AI Model Settings disclosures, and pick a quiz type (`Multiple Choice` or a `Custom` prompt). The result is rendered as markdown and downloadable as Markdown or as a nested JSON tree. Cancel mid-run + refresh-survival behave the same as on the Generate Summary page.

## 🔗 Related

- [`README.md`](README.md) — quick start, supported formats, and the full feature list.
