# File Processor Tests

## 📋 Overview

Tests for document extraction across all supported formats (PDF, EPUB, MOBI, Markdown).

## ▶️ Running

    pytest tests/unit/tools/file_processor

## 🧪 Test Cases (Core Functionality)

Tested across all formats (PDF, EPUB, MOBI, Markdown).

| Area               | Description                                                                                                                                              |
| ------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Section splitting  | Correct sections at each `max_depth` level (0, 1, 2, etc.)                                                                                               |
| Content blocks     | Text and image blocks are extracted in document order                                                                                                    |
| Image embedding    | Images are base64-encoded with correct MIME types                                                                                                        |
| Image DPI          | Higher DPI produces larger images                                                                                                                        |
| `include_images`   | Images excluded from output when set to `false`                                                                                                          |
| Metadata           | Title and author extracted from document properties                                                                                                      |
| Text-only document | Sections contain only text blocks when document has no images                                                                                            |
| Registry           | Correct extractor resolved per extension, case-insensitive matching                                                                                      |
| Utils              | Helper functions for TOC parsing, title normalization, depth validation, and content-block extraction                                                    |
| Inline-image positioning | `extract_content_blocks` produces alternating `[Text, Image, Text, ...]` blocks following the markdown's natural image positions — preserves all images even when the host `pymupdf.Document` has zero raster blocks (regression for vector-rasterized diagrams) |

## 🧪 Test Cases (Edge Cases)

| Case                          | Expected behavior                                |
| ----------------------------- | ------------------------------------------------ |
| Document without TOC          | Returns full document as a single section        |
| Corrupt, empty, missing files | Returns a clear error for each                   |
| Unsupported format            | Returns a clear error                            |
| Special characters in titles  | Unicode, accented characters preserved correctly |
| Empty/whitespace-only content | Returns empty list                               |
| TOC level vs markdown level   | TOC level takes precedence                       |
| Missing or unsafe local image | Reference preserved as markdown text (covers missing files, absolute paths, and `..` traversal) |

## 🧪 Test Cases (Formats)

| Format   | Area                     | Description                                                                                             |
| -------- | ------------------------ | ------------------------------------------------------------------------------------------------------- |
| PDF/MOBI | TOC-based splitting      | Sections split using TOC title matching in text (not markdown heading patterns)                         |
| PDF/MOBI | Printed-TOC body         | Documents with a printed Table of Contents in the body still split correctly — chapter boundaries land at the actual heading, not the TOC entry (regression for the `Wrap Up`-eats-the-book bug) |
| PDF/MOBI | Image-per-chapter routing | Multi-chapter document with one image per chapter ends up with that image in the correct chapter section — never dropped, never all dumped into one section (regression for the intro-networking image-dropping bug) |
| PDF/MOBI | Deep nesting (5+ levels) | `max_depth` correctly limits output across deeply nested TOCs                                           |
| PDF/MOBI | Parameter combinations   | `max_depth` + `include_images` + `image_dpi` all work together                                          |
| PDF      | DPI affects image size   | Higher `image_dpi` produces larger base64 payloads                                                      |
| EPUB     | Path normalization       | Image paths resolved via exact match, filename, `../` removal, partial path, OEBPS prefix, nested paths |
| EPUB     | MIME type preservation   | PNG and JPEG images retain their original MIME types                                                    |
| Markdown | Remote images            | HTTP/HTTPS URLs loaded and embedded as base64 (size cap 5 MB; image-only content types)                 |
| Markdown | Remote image SSRF guard  | Loopback / link-local / private IPs and non-image content types fall back to text reference (no fetch)   |
| Markdown | Remote image failure     | Timeout, connection error, or oversized response preserves the markdown image reference as text          |
| Markdown | Local image sandbox      | Relative paths inside the markdown's directory load; absolute paths and `..` segments fall back to text  |
| Markdown | Frontmatter metadata     | Title and author extracted from YAML frontmatter                                                        |

## 📁 Test Fixtures

Tests create documents programmatically — no committed fixture files. Each format strategy's tests build minimal documents in memory (e.g., PyMuPDF for PDF/MOBI, ebooklib for EPUB, plain strings for Markdown).

## 🔗 Shared Utilities

Helper functions shared across format strategy tests:

- Assertion helpers for content blocks (text presence, image count, MIME types)
- Test document builders (minimal valid documents for each format)
- Depth-based expected content lookups
