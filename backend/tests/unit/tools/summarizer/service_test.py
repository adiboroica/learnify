"""Unit tests for the summarizer service."""

import asyncio

import pytest
from unittest.mock import patch, MagicMock

from tools.summarizer.models import SummarizeRequest, Section, ProgressUpdate
from tools.summarizer.service import summarize_sections


def _make_section(title="Chapter 1", level=1, text="Some content."):
    return Section(
        title=title,
        level=level,
        content=[{"type": "input_text", "text": text}],
    )


def _make_request(sections=None, model="gpt-5.4", prompt="Summarize this.", model_params=None):
    return SummarizeRequest(
        sections=[_make_section()] if sections is None else sections,
        model=model,
        prompt=prompt,
        model_params=model_params if model_params is not None else {},
    )


async def _collect_updates(request):
    updates = []
    async for update in summarize_sections(request):
        updates.append(update)
    return updates


# ============================================================================
# Single-pass tests
# ============================================================================


class TestSinglePass:
    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_produces_summary(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "This is a summary."
        mock_create.return_value = mock_provider

        updates = await _collect_updates(_make_request())

        complete = [u for u in updates if u.status == "complete"]
        assert len(complete) == 1
        assert "This is a summary." in complete[0].result

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_title_in_output(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Summary text."
        mock_create.return_value = mock_provider

        request = _make_request(sections=[_make_section(title="My Chapter")])
        updates = await _collect_updates(request)

        complete = [u for u in updates if u.status == "complete"][0]
        assert "## 1️⃣ My Chapter" in complete.result

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_prompt_forwarded(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Summary."
        mock_create.return_value = mock_provider

        request = _make_request(prompt="Custom prompt here")
        await _collect_updates(request)

        call_args = mock_provider.generate.call_args
        assert call_args[0][0] == "Custom prompt here"

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_model_params_forwarded(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Summary."
        mock_create.return_value = mock_provider

        params = {"temperature": 0.7, "top_p": 0.9}
        request = _make_request(model_params=params)
        await _collect_updates(request)

        call_args = mock_provider.generate.call_args
        assert call_args[0][2] == params


# ============================================================================
# Progress updates tests
# ============================================================================


class TestProgressUpdates:
    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_started_event(self, mock_needs, mock_create):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="S"))

        updates = await _collect_updates(_make_request())

        started = [u for u in updates if u.status == "started"]
        assert len(started) == 1
        assert started[0].total == 1

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_processing_event_with_counters(self, mock_needs, mock_create):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="S"))

        sections = [_make_section(title=f"Ch {i}") for i in range(3)]
        request = _make_request(sections=sections)
        updates = await _collect_updates(request)

        processing = [u for u in updates if u.status == "processing"]
        assert len(processing) == 3
        assert processing[0].current == 1
        assert processing[0].total == 3
        assert processing[2].current == 3

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_complete_event(self, mock_needs, mock_create):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="S"))

        updates = await _collect_updates(_make_request())

        complete = [u for u in updates if u.status == "complete"]
        assert len(complete) == 1
        assert complete[0].result is not None
        assert complete[0].current == 1
        assert complete[0].total == 1

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_event_order(self, mock_needs, mock_create):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="S"))

        updates = await _collect_updates(_make_request())
        statuses = [u.status for u in updates]

        assert statuses[0] == "started"
        assert statuses[-1] == "complete"
        assert "processing" in statuses


# ============================================================================
# Map-reduce tests
# ============================================================================


class TestMapReduce:
    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=True)
    @patch("tools.summarizer.service.chunk_content")
    async def test_chunks_large_section(self, mock_chunk, mock_needs, mock_create):
        mock_chunk.return_value = [
            [{"type": "input_text", "text": "chunk 1"}],
            [{"type": "input_text", "text": "chunk 2"}],
        ]
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = [
            "Summary of chunk 1",
            "Summary of chunk 2",
            "Combined summary",
        ]
        mock_create.return_value = mock_provider

        updates = await _collect_updates(_make_request())

        # Should have chunking and reducing events
        statuses = [u.status for u in updates]
        assert "chunking" in statuses
        assert "reducing" in statuses

        complete = [u for u in updates if u.status == "complete"][0]
        assert "Combined summary" in complete.result

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=True)
    @patch("tools.summarizer.service.chunk_content")
    async def test_reduce_uses_combine_prompt(self, mock_chunk, mock_needs, mock_create):
        mock_chunk.return_value = [
            [{"type": "input_text", "text": "chunk"}],
        ]
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = ["Chunk summary", "Final"]
        mock_create.return_value = mock_provider

        await _collect_updates(_make_request())

        # Second call (reduce) should use COMBINE_PROMPT
        from tools.summarizer.service import COMBINE_PROMPT
        calls = mock_provider.generate.call_args_list
        assert calls[1][0][0] == COMBINE_PROMPT


# ============================================================================
# Error handling tests
# ============================================================================


class TestErrorHandling:
    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_single_section_error_continues(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = [
            Exception("API error"),
            "Summary of ch2",
        ]
        mock_create.return_value = mock_provider

        sections = [_make_section(title="Ch1"), _make_section(title="Ch2")]
        request = _make_request(sections=sections)
        updates = await _collect_updates(request)

        complete = [u for u in updates if u.status == "complete"][0]
        assert "[Error: Could not summarize this section]" in complete.result
        assert "Summary of ch2" in complete.result

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_all_sections_error(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = Exception("API down")
        mock_create.return_value = mock_provider

        sections = [_make_section(title="Ch1"), _make_section(title="Ch2")]
        request = _make_request(sections=sections)
        updates = await _collect_updates(request)

        complete = [u for u in updates if u.status == "complete"]
        assert len(complete) == 1
        assert "[Error" in complete[0].result

    @pytest.mark.asyncio
    async def test_empty_sections(self):
        request = _make_request(sections=[])
        updates = await _collect_updates(request)

        statuses = [u.status for u in updates]
        assert "started" in statuses
        assert "complete" in statuses

        complete = [u for u in updates if u.status == "complete"][0]
        assert complete.result == ""

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_cancellation_yields_partial_result_event(
        self, mock_needs, mock_create
    ):
        # When a run is cancelled mid-flight, the generator should yield a
        # final `cancelled` event carrying whatever sections finished —
        # the user keeps the AI work already paid for.
        mock_provider = MagicMock()
        # Section 1 returns a real summary; section 2's call awaits forever
        # so cancellation lands while it's running. asyncio.to_thread is
        # what the service awaits, and provider.generate runs in a thread —
        # the simplest reproducible setup is a side_effect that blocks.
        seen_calls = 0

        def slow_generate(*args, **kwargs):
            nonlocal seen_calls
            seen_calls += 1
            if seen_calls == 1:
                return "Summary of section 1"
            # Block long enough for the cancel to land.
            import time as _time
            _time.sleep(5)
            return "never"

        mock_provider.generate.side_effect = slow_generate
        mock_create.return_value = mock_provider

        sections = [
            _make_section(title="Ch1"),
            _make_section(title="Ch2"),
            _make_section(title="Ch3"),
        ]
        request = _make_request(sections=sections)

        events: list[ProgressUpdate] = []

        async def consume():
            async for event in summarize_sections(request):
                events.append(event)

        task = asyncio.create_task(consume())
        # Wait until section 1 has finished and section 2 is in flight.
        for _ in range(200):
            if any(
                e.status == "processing" and "section 2" in e.message
                for e in events
            ):
                break
            await asyncio.sleep(0.02)

        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        # Last event must be the cancelled one with the section-1 summary
        # captured.
        cancelled = [e for e in events if e.status == "cancelled"]
        assert len(cancelled) == 1
        assert cancelled[0].current == 1   # one section finished before cancel
        assert cancelled[0].total == 3
        assert "Summary of section 1" in cancelled[0].result
        assert len(cancelled[0].result_sections) == 1

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_per_section_error_message_includes_type_and_title(
        self, mock_needs, mock_create
    ):
        # Regression for the user's "could not convert string to float: ''"
        # complaint — when a section fails, the SSE message must surface the
        # exception type and the section title so the failure is debuggable
        # without a server-side traceback.
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = ValueError(
            "could not convert string to float: ''"
        )
        mock_create.return_value = mock_provider

        request = _make_request(sections=[_make_section(title="Networking Basics")])
        updates = await _collect_updates(request)

        error_messages = [
            u.message for u in updates
            if u.status == "processing" and u.message.startswith("Error")
        ]
        assert len(error_messages) == 1
        msg = error_messages[0]
        assert "ValueError" in msg
        assert "Networking Basics" in msg
        assert "could not convert string to float" in msg


# ============================================================================
# Output format tests
# ============================================================================


class TestOutputFormat:
    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_multiple_sections_concatenated(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = ["Summary 1", "Summary 2"]
        mock_create.return_value = mock_provider

        sections = [
            _make_section(title="Chapter 1"),
            _make_section(title="Chapter 2"),
        ]
        request = _make_request(sections=sections)
        updates = await _collect_updates(request)

        complete = [u for u in updates if u.status == "complete"][0]
        assert "## 1️⃣ Chapter 1" in complete.result
        assert "Summary 1" in complete.result
        assert "## 1️⃣ Chapter 2" in complete.result
        assert "Summary 2" in complete.result

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_single_section_no_reduce(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Single summary"
        mock_create.return_value = mock_provider

        updates = await _collect_updates(_make_request())

        statuses = [u.status for u in updates]
        assert "reducing" not in statuses
        assert "chunking" not in statuses


# ============================================================================
# result_sections (per-section structured output) tests
# ============================================================================


class TestResultSections:
    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_complete_event_has_result_sections(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Summary text"
        mock_create.return_value = mock_provider

        sections = [
            _make_section(title="Ch 1", level=1),
            _make_section(title="Ch 2", level=1),
        ]
        updates = await _collect_updates(_make_request(sections=sections))

        complete = [u for u in updates if u.status == "complete"][0]
        assert complete.result_sections is not None
        assert len(complete.result_sections) == 2
        assert complete.result_sections[0].title == "Ch 1"
        assert complete.result_sections[0].level == 1
        # Tools emit FLAT result_sections; they're raw AI output, not the
        # emoji-prefixed _format_ai_response version.
        assert complete.result_sections[0].content == "Summary text"

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_result_sections_preserves_levels(self, mock_needs, mock_create):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="S"))

        sections = [
            _make_section(title="Book", level=1),
            _make_section(title="Ch", level=2),
            _make_section(title="Sec", level=3),
        ]
        updates = await _collect_updates(_make_request(sections=sections))

        complete = [u for u in updates if u.status == "complete"][0]
        levels = [rs.level for rs in complete.result_sections]
        assert levels == [1, 2, 3]

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.create_provider")
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    async def test_result_sections_includes_error_sentinel_for_failed_section(
        self, mock_needs, mock_create
    ):
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = [Exception("API down"), "OK"]
        mock_create.return_value = mock_provider

        sections = [_make_section(title="Bad"), _make_section(title="Good")]
        updates = await _collect_updates(_make_request(sections=sections))

        complete = [u for u in updates if u.status == "complete"][0]
        assert complete.result_sections is not None
        assert len(complete.result_sections) == 2
        assert "[Error" in complete.result_sections[0].content
        assert complete.result_sections[1].content == "OK"

    @pytest.mark.asyncio
    async def test_empty_sections_yields_empty_result_sections(self):
        request = _make_request(sections=[])
        updates = await _collect_updates(request)

        complete = [u for u in updates if u.status == "complete"][0]
        assert complete.result_sections == []
