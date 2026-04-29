# Image Extractor Tests

## 📋 Overview

Tests for image extraction across all supported formats (PDF, EPUB, MOBI).

## ▶️ Running

    pytest tests/unit/tools/image_extractor

## 🧪 Test Cases (Core Functionality)

| Area             | Description                                                       |
| ---------------- | ----------------------------------------------------------------- |
| Image extraction | All images in the document are extracted                          |
| Image format     | Original format (PNG, JPEG, etc.) is preserved                    |
| ZIP structure    | Output is a valid ZIP archive                                     |
| Naming           | Files are zero-padded and sequential (e.g., `001.png`, `002.jpg`) |
| DPI              | `image_dpi` parameter affects extracted image resolution          |

## 🧪 Test Cases (Edge Cases)

| Case                          | Expected behavior                                                  |
| ----------------------------- | ------------------------------------------------------------------ |
| Document with no images       | Returns an empty ZIP archive                                       |
| Single image document         | ZIP contains one file named `1.png` (no padding)                   |
| Password-protected PDF        | Returns a clear error                                              |
| Corrupt, empty files          | Returns a clear error                                              |
| Unsupported format (Markdown) | Returns a clear error                                              |
| Large number of images        | Padding adjusts to total count (e.g., `0001.png` for 1000+ images) |
