# Image Extractor

Extracts all images from a document and packages them into a ZIP archive.

## 📋 Overview

The image extractor pulls every image from a supported document and returns them as a ZIP file. Unlike the file processor (which embeds images as base64 within sections), this tool focuses on extracting images as standalone files at their original quality.

## 📄 Supported Formats

| Format   | Library  |
| -------- | -------- |
| PDF      | PyMuPDF  |
| EPUB     | ebooklib |
| MOBI     | PyMuPDF  |

Markdown is not supported — its images are external references (URLs or file paths), not embedded in the document.

## 📥 Input

| Parameter   | Default | Description                       |
| ----------- | ------- | --------------------------------- |
| File bytes  | —       | The uploaded document             |
| `image_dpi` | `300`   | Resolution for extracted images   |

## 📤 Output

A ZIP archive containing all extracted images, named sequentially with zero-padded indices (e.g., `001.png`, `002.jpg`, ... `099.png`). The padding width adjusts to the total number of images. The original image format is preserved.

## 🏗️ Design

- **Same libraries as the file processor** — PyMuPDF for PDF/MOBI, ebooklib for EPUB; no code shared directly (tools stay independent)
- **Images-only path** — skips text extraction, TOC parsing, and section splitting; the tool only walks document resources and writes bytes to a ZIP
- **Preserves original format** — images are written with their source MIME type (PNG stays PNG, JPEG stays JPEG); no re-encoding unless `image_dpi` forces a rasterization

## 🔗 Dependencies

- No dependency on other tools (does not call file processor)
- No dependency on `libs/ai_client` (no AI involved)
