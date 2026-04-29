# Tests

## 📋 Overview

Tests are organized into three categories, each with a distinct purpose.

## 🧪 Test Categories

| Category     | Purpose                                            | Location                  |
| ------------ | -------------------------------------------------- | ------------------------- |
| Unit         | Test individual modules in isolation               | `tests/unit/`             |
| Integration  | Test API endpoints with real HTTP requests         | `tests/integration/`      |
| Architecture | Verify dependency rules between modules            | `tests/architecture/`     |

## ▶️ Running

    # All tests
    pytest

    # By category
    pytest tests/unit
    pytest tests/integration
    pytest tests/architecture

    # Single module
    pytest tests/unit/tools/file_processor

## 📝 Conventions

- Test files are named `*_test.py`
- Test directories mirror the source structure (e.g., `tests/unit/tools/file_processor/` tests `src/tools/file_processor/`)
- Unit tests mock external dependencies (AI APIs, file I/O)
- Integration tests run against the FastAPI app using `httpx`
- Architecture tests use `import-linter` to enforce module boundaries; contracts live in `tests/architecture/.importlinter` and are run by a single `dependency_test.py`

## 📂 Sub-Module Documentation

- [`unit/`](unit/) — see each module's nested `README.md` for area / case tables (e.g., `unit/tools/file_processor/README.md`).
- [`integration/api/README.md`](integration/api/README.md) — API endpoint integration tests.
- [`architecture/README.md`](architecture/README.md) — `import-linter` contract list.
