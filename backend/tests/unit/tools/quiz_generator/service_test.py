"""Unit tests for the quiz generator service."""

import pytest
from unittest.mock import patch, MagicMock

from tools.quiz_generator.models import QuizRequest, Section, ProgressUpdate
from tools.quiz_generator.service import generate_quizzes


def _make_section(title="Chapter 1", level=1, text="Some content."):
    return Section(
        title=title,
        level=level,
        content=[{"type": "input_text", "text": text}],
    )


def _make_request(sections=None, model="gpt-5.4", prompt="Generate quiz.", model_params=None):
    return QuizRequest(
        sections=[_make_section()] if sections is None else sections,
        model=model,
        prompt=prompt,
        model_params=model_params if model_params is not None else {},
    )


async def _collect_updates(request):
    updates = []
    async for update in generate_quizzes(request):
        updates.append(update)
    return updates


# ============================================================================
# Single-pass tests
# ============================================================================


class TestSinglePass:
    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_produces_quiz(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "**Q:** What is X?\n- A) ...\n- B) ..."
        mock_create.return_value = mock_provider

        updates = await _collect_updates(_make_request())

        complete = [u for u in updates if u.status == "complete"]
        assert len(complete) == 1
        assert "What is X?" in complete[0].result

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_title_in_output(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Quiz content."
        mock_create.return_value = mock_provider

        request = _make_request(sections=[_make_section(title="My Chapter")])
        updates = await _collect_updates(request)

        complete = [u for u in updates if u.status == "complete"][0]
        assert "## 1️⃣ My Chapter" in complete.result

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_prompt_forwarded(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Quiz."
        mock_create.return_value = mock_provider

        request = _make_request(prompt="Make MCQ questions")
        await _collect_updates(request)

        call_args = mock_provider.generate.call_args
        assert call_args[0][0] == "Make MCQ questions"

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_model_params_forwarded(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Quiz."
        mock_create.return_value = mock_provider

        params = {"temperature": 0.8}
        request = _make_request(model_params=params)
        await _collect_updates(request)

        call_args = mock_provider.generate.call_args
        assert call_args[0][2] == params

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_summary_as_input(self, mock_needs, mock_create):
        """Should accept previously generated summaries as section content."""
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Quiz from summary."
        mock_create.return_value = mock_provider

        summary_section = Section(
            title="Chapter 1 Summary",
            level=1,
            content=[{"type": "input_text", "text": "## Key Points\n- Point 1\n- Point 2"}],
        )
        request = _make_request(sections=[summary_section])
        updates = await _collect_updates(request)

        complete = [u for u in updates if u.status == "complete"][0]
        assert "Quiz from summary." in complete.result


# ============================================================================
# Progress updates tests
# ============================================================================


class TestProgressUpdates:
    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_started_event(self, mock_needs, mock_create):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Q"))

        updates = await _collect_updates(_make_request())

        started = [u for u in updates if u.status == "started"]
        assert len(started) == 1
        assert started[0].total == 1

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_processing_event_with_counters(self, mock_needs, mock_create):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Q"))

        sections = [_make_section(title=f"Ch {i}") for i in range(3)]
        request = _make_request(sections=sections)
        updates = await _collect_updates(request)

        processing = [u for u in updates if u.status == "processing"]
        assert len(processing) == 3
        assert processing[0].current == 1
        assert processing[0].total == 3
        assert processing[2].current == 3

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_event_order(self, mock_needs, mock_create):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Q"))

        updates = await _collect_updates(_make_request())
        statuses = [u.status for u in updates]

        assert statuses[0] == "started"
        assert statuses[-1] == "complete"
        assert "processing" in statuses


# ============================================================================
# Map-only chunking tests
# ============================================================================


class TestMapOnlyChunking:
    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=True)
    @patch("tools.quiz_generator.service.chunk_content")
    async def test_chunks_large_section(self, mock_chunk, mock_needs, mock_create):
        mock_chunk.return_value = [
            [{"type": "input_text", "text": "chunk 1"}],
            [{"type": "input_text", "text": "chunk 2"}],
        ]
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = ["Quiz part 1", "Quiz part 2"]
        mock_create.return_value = mock_provider

        updates = await _collect_updates(_make_request())

        statuses = [u.status for u in updates]
        assert "chunking" in statuses

        complete = [u for u in updates if u.status == "complete"][0]
        assert "Quiz part 1" in complete.result
        assert "Quiz part 2" in complete.result

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=True)
    @patch("tools.quiz_generator.service.chunk_content")
    async def test_no_reduce_phase(self, mock_chunk, mock_needs, mock_create):
        """Map-only: should NOT have a reducing event."""
        mock_chunk.return_value = [
            [{"type": "input_text", "text": "chunk"}],
        ]
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Quiz"
        mock_create.return_value = mock_provider

        updates = await _collect_updates(_make_request())

        statuses = [u.status for u in updates]
        assert "reducing" not in statuses

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=True)
    @patch("tools.quiz_generator.service.chunk_content")
    async def test_chunk_parts_labeled(self, mock_chunk, mock_needs, mock_create):
        mock_chunk.return_value = [
            [{"type": "input_text", "text": "chunk 1"}],
            [{"type": "input_text", "text": "chunk 2"}],
        ]
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = ["Q1", "Q2"]
        mock_create.return_value = mock_provider

        updates = await _collect_updates(_make_request())

        complete = [u for u in updates if u.status == "complete"][0]
        assert "## Part 1" in complete.result
        assert "## Part 2" in complete.result


# ============================================================================
# Error handling tests
# ============================================================================


class TestErrorHandling:
    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_single_section_error_continues(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = [
            Exception("API error"),
            "Quiz for ch2",
        ]
        mock_create.return_value = mock_provider

        sections = [_make_section(title="Ch1"), _make_section(title="Ch2")]
        request = _make_request(sections=sections)
        updates = await _collect_updates(request)

        complete = [u for u in updates if u.status == "complete"][0]
        assert "[Error: Could not generate quiz]" in complete.result
        assert "Quiz for ch2" in complete.result

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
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


# ============================================================================
# Output format tests
# ============================================================================


class TestOutputFormat:
    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_multiple_sections_concatenated(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.side_effect = ["Quiz 1", "Quiz 2"]
        mock_create.return_value = mock_provider

        sections = [
            _make_section(title="Chapter 1"),
            _make_section(title="Chapter 2"),
        ]
        request = _make_request(sections=sections)
        updates = await _collect_updates(request)

        complete = [u for u in updates if u.status == "complete"][0]
        assert "## 1️⃣ Chapter 1" in complete.result
        assert "Quiz 1" in complete.result
        assert "## 1️⃣ Chapter 2" in complete.result
        assert "Quiz 2" in complete.result


# ============================================================================
# result_sections (per-section structured output) tests
# ============================================================================


class TestResultSections:
    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_complete_event_has_result_sections(self, mock_needs, mock_create):
        mock_provider = MagicMock()
        mock_provider.generate.return_value = "Quiz text"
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
        # Tools emit FLAT result_sections; raw AI output, not the
        # _format_ai_response (emoji-prefixed) version.
        assert complete.result_sections[0].content == "Quiz text"

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    async def test_result_sections_preserves_levels(self, mock_needs, mock_create):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Q"))

        sections = [
            _make_section(title="Book", level=1),
            _make_section(title="Ch", level=2),
            _make_section(title="Sec", level=3),
        ]
        updates = await _collect_updates(_make_request(sections=sections))

        complete = [u for u in updates if u.status == "complete"][0]
        assert [rs.level for rs in complete.result_sections] == [1, 2, 3]

    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.create_provider")
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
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
        updates = await _collect_updates(_make_request(sections=[]))

        complete = [u for u in updates if u.status == "complete"][0]
        assert complete.result_sections == []
