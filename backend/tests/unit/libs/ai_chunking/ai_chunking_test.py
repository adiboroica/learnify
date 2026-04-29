"""Unit tests for libs.ai_chunking — shared chunking helpers."""

from unittest.mock import patch

import pytest

from libs.ai_chunking import (
    CHUNKING_BUFFER_TOKENS,
    format_ai_response,
    needs_chunking,
    chunk_content,
)


class TestConstant:
    def test_buffer_tokens_value(self):
        # Stable contract — if we change this, summarizer/quiz behave differently.
        assert CHUNKING_BUFFER_TOKENS == 100


class TestFormatAiResponse:
    def test_combines_title_and_shifted_body(self):
        result = format_ai_response("# AI Heading\n\nbody text", title="Chapter 1", level=1)
        # Section title: ## 1️⃣ Chapter 1   (level 1 → ## prefix)
        # Body shift:  level+1 = 2, so the AI's '# ' becomes '### '
        assert "## 1️⃣ Chapter 1" in result
        assert "### AI Heading" in result
        assert "body text" in result

    def test_handles_empty_ai_text(self):
        result = format_ai_response("", title="Empty", level=1)
        assert "## 1️⃣ Empty" in result

    def test_caps_heading_shift_at_h6(self):
        # level=5 → headings shifted by 6 → AI's '# ' becomes '######' (max).
        result = format_ai_response("# Top", title="Deep", level=5)
        assert "###### Top" in result


class TestNeedsChunking:
    @patch("libs.ai_chunking.get_effective_limit", return_value=100)
    @patch("libs.ai_chunking.estimate_tokens")
    def test_false_when_under_limit(self, mock_tokens, mock_limit):
        # prompt=30 tokens, content=40 tokens, effective=100 → 70 ≤ 100 → False
        mock_tokens.side_effect = [30, 40]
        assert needs_chunking("model", "prompt", [{"type": "input_text", "text": "x"}]) is False

    @patch("libs.ai_chunking.get_effective_limit", return_value=100)
    @patch("libs.ai_chunking.estimate_tokens")
    def test_true_when_over_limit(self, mock_tokens, mock_limit):
        mock_tokens.side_effect = [60, 50]
        assert needs_chunking("model", "prompt", [{"type": "input_text", "text": "x"}]) is True

    @patch("libs.ai_chunking.get_effective_limit", return_value=100)
    @patch("libs.ai_chunking.estimate_tokens")
    def test_false_at_exact_limit(self, mock_tokens, mock_limit):
        # 50 + 50 == 100 → not strictly greater → False
        mock_tokens.side_effect = [50, 50]
        assert needs_chunking("model", "prompt", [{"type": "input_text", "text": "x"}]) is False


class TestChunkContent:
    @patch("libs.ai_chunking.split_content")
    @patch("libs.ai_chunking.get_effective_limit", return_value=1000)
    @patch("libs.ai_chunking.estimate_tokens", return_value=200)
    def test_subtracts_buffer_from_max(self, mock_tokens, mock_limit, mock_split):
        # effective=1000, prompt=200, buffer=100 → max_content_tokens=700
        chunk_content("model", "prompt", [{"type": "input_text", "text": "x"}])
        called_args = mock_split.call_args[0]
        assert called_args[1] == 700  # the max-tokens arg passed to split_content

    @patch("libs.ai_chunking.split_content")
    @patch("libs.ai_chunking.get_effective_limit", return_value=1000)
    @patch("libs.ai_chunking.estimate_tokens", return_value=0)
    def test_returns_split_content_result(self, mock_tokens, mock_limit, mock_split):
        mock_split.return_value = [["chunk1"], ["chunk2"]]
        result = chunk_content("model", "prompt", [{"type": "input_text", "text": "x"}])
        assert result == [["chunk1"], ["chunk2"]]
