# Screenshots

A visual tour of each page of the running app. Static PNGs live in `docs/screenshots/`.

## Home

![Learnify home page](docs/screenshots/01-home.png)

Sidebar lists the four tools; main pane shows a card per tool and a callout for supported document formats.

## Extract Content

![Extract Content page](docs/screenshots/05-extract.png)

Parses a document into the same nested JSON tree the other tools consume internally and downloads it as a `.json` file. Settings control split depth, image inclusion, and image DPI.

## Extract Images

![Extract Images page](docs/screenshots/04-images.png)

Pulls every image out of a document and packages them as a ZIP. Markdown is excluded — its images are external references, not embedded data.

## Generate Summary

![Generate Summary page](docs/screenshots/02-summarizer.png)

Upload a document, pick a prompt style (`Bullet Points`, `Narrative`, or `Custom`), and read the result as markdown — or download it as Markdown or as a per-section JSON tree.

Mid-run `Cancel` keeps the sections that already finished, and refresh / navigation survives via a server-side job that the page reconnects to on next mount.

## Generate Quizzes

![Generate Quizzes page](docs/screenshots/03-quiz.png)

Same flow as Generate Summary but for quizzes — pick `Multiple Choice` or a `Custom` prompt. Cancel + refresh-survival behave the same.

## 🔗 Related

- [`README.md`](README.md) — quick start, supported formats, and the full feature list.
