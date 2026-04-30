"""Unit tests for app.api.sse — SSE generator."""

import json
from typing import AsyncGenerator, List

import pytest

from app.api.sse import sse_generator
from app.schemas.common import ProgressUpdate, ResultSection


async def _async_iter(items: List[ProgressUpdate]) -> AsyncGenerator[ProgressUpdate, None]:
    for item in items:
        yield item


class TestSseGenerator:
    @pytest.mark.asyncio
    async def test_emits_data_lines_with_double_newline(self):
        updates = [
            ProgressUpdate(status="started", message="go", total=2),
            ProgressUpdate(status="complete", message="done", current=2, total=2),
        ]
        out = []
        async for chunk in sse_generator(_async_iter(updates)):
            out.append(chunk)
        assert all(line.startswith("data: ") for line in out)
        assert all(line.endswith("\n\n") for line in out)
        assert len(out) == 2

    @pytest.mark.asyncio
    async def test_payload_is_valid_json(self):
        updates = [ProgressUpdate(status="started", message="go", total=1)]
        async for chunk in sse_generator(_async_iter(updates)):
            payload = chunk[len("data: "): -2]  # strip prefix + trailing \n\n
            parsed = json.loads(payload)
            assert parsed["status"] == "started"
            assert parsed["message"] == "go"
            assert parsed["total"] == 1

    @pytest.mark.asyncio
    async def test_excludes_none_fields(self):
        # current, total, result, result_section are None on a started event.
        updates = [ProgressUpdate(status="started", message="go")]
        async for chunk in sse_generator(_async_iter(updates)):
            payload = chunk[len("data: "): -2]
            parsed = json.loads(payload)
            assert "current" not in parsed
            assert "total" not in parsed
            assert "result" not in parsed
            assert "result_section" not in parsed

    @pytest.mark.asyncio
    async def test_complete_event_includes_result_section(self):
        rs = ResultSection(
            level=0,
            title="Doc",
            content="",
            children=[ResultSection(level=1, title="Ch1", content="summary")],
        )
        updates = [
            ProgressUpdate(
                status="complete",
                message="done",
                current=1,
                total=1,
                result="# Doc\n\n## 1️⃣ Ch1\n\nsummary",
                result_section=rs,
            )
        ]
        async for chunk in sse_generator(_async_iter(updates)):
            payload = chunk[len("data: "): -2]
            parsed = json.loads(payload)
            assert parsed["status"] == "complete"
            assert parsed["result"].startswith("# Doc")
            # Single object, not a list.
            assert isinstance(parsed["result_section"], dict)
            assert parsed["result_section"]["title"] == "Doc"
            assert parsed["result_section"]["children"][0]["title"] == "Ch1"

    @pytest.mark.asyncio
    async def test_empty_iterator_yields_nothing(self):
        chunks = [c async for c in sse_generator(_async_iter([]))]
        assert chunks == []
