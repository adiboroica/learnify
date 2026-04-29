# Libs

Shared infrastructure libraries used by tools and the app layer.

## 📋 Overview

Libs provide cross-cutting functionality that multiple tools need. They sit between tools and the app layer — tools may import from libs, and the app may import from libs.

## 📚 Available Libs

| Lib                  | Description                                                                |
| -------------------- | -------------------------------------------------------------------------- |
| `ai_client`          | AI provider abstraction for OpenAI and Anthropic with token management     |
| `ai_chunking`        | Per-section chunking + AI-response markdown formatting (used by tools)     |
| `markdown_formatter` | Heading-level helpers for shaping AI-generated markdown output             |

## 🤔 When to Create a New Lib

Create a new lib when:

- Two or more tools need the same functionality
- The functionality is generic infrastructure, not domain-specific

Keep it in a tool when:

- Only one tool uses it
- It's tightly coupled to that tool's domain logic

## 📂 Sub-Module Documentation

- [`ai_client/README.md`](ai_client/README.md) — provider abstraction over OpenAI + Anthropic, token management, rate limiting.
- [`ai_chunking/README.md`](ai_chunking/README.md) — chunk decisions and per-section AI-response wrapping (used by summarizer + quiz_generator).
- [`markdown_formatter/README.md`](markdown_formatter/README.md) — heading-level helpers for AI markdown output.
