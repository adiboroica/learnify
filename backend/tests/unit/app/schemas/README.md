# Schemas Tests

## 📋 Overview

Pydantic-level validation tests for shared response and SSE event payload schemas defined in `src/app/schemas/common.py`.

## ▶️ Running

    pytest tests/unit/app/schemas

## 🧪 Test Cases (Core Functionality)

| Area                              | Description                                                                                |
| --------------------------------- | ------------------------------------------------------------------------------------------ |
| `SectionSchema` level boundaries  | `level` accepts 0–6; default is 1                                                          |
| `SectionSchema` self-referential  | `children` defaults to `[]`; accepts nested `SectionSchema` instances                      |
| `ResultSection` self-referential  | Same — `children` defaults to `[]`; nested `ResultSection`s round-trip                     |
| `ProgressUpdate` shape            | Minimal `(status, message)` validates; full event with `result` + `result_sections` works  |
| `ContentBlock` discriminator      | `TextContent` produces `type: "text"`; `ImageContent` produces `type: "image"`; mixed list of dicts validates against the discriminated union |

## 🧪 Test Cases (Edge Cases)

| Case                                            | Expected Behavior      |
| ----------------------------------------------- | ---------------------- |
| `SectionSchema` `level=7` or `level=-1`         | `ValidationError`      |
| `ResultSection` `level=7` or `level=-1`         | `ValidationError`      |
| `ProgressUpdate` missing `status`               | `ValidationError`      |
| `ProgressUpdate` missing `message`              | `ValidationError`      |
| `SectionSchema.content` with unknown block type | `ValidationError` (discriminator rejects `audio` etc.) |
