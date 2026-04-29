# Architecture Tests

`dependency-cruiser` contracts and statement-level rules that enforce the layering documented in [`../../README.md`](../../README.md). Any change that violates an import boundary fails the test suite before it lands.

## 📋 Overview

Module-level contracts live in `.dependency-cruiser.cjs` and are enforced by `boundaries.test.ts`, which invokes `depcruise` via subprocess. Statement-level contracts live in `purity.test.ts`, which scans file contents directly. Both wrappers run as part of `npm test` alongside every other test layer.

## ▶️ Running

    npm test                          # all architecture tests
    npm run test:arch                 # depcruise only (faster iteration)

## 📐 Rules Enforced

Two kinds of rule, split by the tool that enforces them.

### Module-level (`boundaries.test.ts`)

Forbidden import edges between layers, validated by `dependency-cruiser`.

| Rule                                       | Description                                                                                                                  |
| ------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| `src/lib/types.ts` is a leaf               | Must not import from anywhere else under `src/`                                                                              |
| `src/lib/` has no internal imports         | Must not import from `src/app/`, `src/components/`, or `src/hooks/`                                                          |
| `src/hooks/` imports only from `src/lib/`  | Must not import from `src/app/` or `src/components/`                                                                         |
| Components don't import from pages         | `src/components/` must not import from `src/app/`                                                                            |
| `src/components/ui/` is leaf-ish           | shadcn primitives import only types and the `cn()` helper — no API client, SSE parser, hooks, business components, or pages   |
| Pages are independent                      | No file under `src/app/<X>/` imports from `src/app/<Y>/` for any `X ≠ Y`                                                     |
| No circular imports                        | `dependency-cruiser` built-in — no module pair where `A` imports `B` and `B` imports `A`                                     |

### Statement-level (`purity.test.ts`)

Forbidden named imports inside specific folders, validated by direct content scans.

| Rule                          | Description                                                                                                                                                  |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `src/lib/` doesn't import React | No file under `src/lib/**/*.ts(x)` imports from `"react"` or `"react-dom"`. Locks in the framework-agnostic intent of the lib layer (api.ts, sse.ts, download-json.ts, types.ts, utils.ts, prompts.ts). |
