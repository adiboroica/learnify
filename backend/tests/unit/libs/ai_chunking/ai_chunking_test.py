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
        # Two top-level siblings → not a wrapper, both stay, both shift.
        # Section title at `##`; AI top-level at `###`.
        result = format_ai_response(
            "# Heading A\n\nbody\n\n# Heading B\n\nmore body",
            title="Chapter 1",
            level=1,
        )
        assert "## 1️⃣ Chapter 1" in result
        assert "### Heading A" in result
        assert "### Heading B" in result
        assert "body" in result

    def test_handles_empty_ai_text(self):
        result = format_ai_response("", title="Empty", level=1)
        assert "## 1️⃣ Empty" in result

    def test_caps_heading_shift_at_h6(self):
        # level=5 → section title at `######`; AI's `#` (min depth 1)
        # targets level+2=7, capped at h6.
        result = format_ai_response(
            "# Top A\n\n# Top B", title="Deep", level=5
        )
        # Both AI top-levels shifted and capped at six hashes.
        assert "###### Top A" in result
        assert "###### Top B" in result

    def test_normalises_when_ai_emits_h2_top_level(self):
        # Regression for the "##→####" skip — the AI used `##` as its
        # top-level. With multiple `##` siblings, this is real subsection
        # structure (not a wrapper), so the auto-normalise must land
        # them at `###` (one deeper than the `## section title`),
        # not at `####`.
        result = format_ai_response(
            "## Foo\n\nbody\n\n## Bar\n\n### Baz",
            title="Chapter 1",
            level=1,
        )
        assert "## 1️⃣ Chapter 1" in result
        assert "### Foo" in result
        assert "### Bar" in result
        assert "#### Baz" in result
        # Specifically: no `####` immediately under the section title.
        assert "#### Foo" not in result

    def test_normalises_when_ai_emits_h3_top_level(self):
        # AI overshoots even further. min=3 with siblings → no strip.
        # target=level+2=3, offset=0.
        result = format_ai_response(
            "### Foo\n\nbody\n\n### Bar\n\n#### Baz",
            title="Chapter 1",
            level=1,
        )
        assert "### Foo" in result
        assert "### Bar" in result
        assert "#### Baz" in result

    def test_normalises_at_higher_section_level(self):
        # level=2 → section title is `### 2️⃣ X` (3 hashes); AI top-level
        # should land at 4 hashes. Two top-level AI siblings to avoid the
        # wrapper-strip.
        result = format_ai_response(
            "# Foo\n\n# Bar", title="X", level=2
        )
        assert "### 2️⃣ X" in result
        assert "#### Foo" in result
        assert "#### Bar" in result

    def test_text_without_headings_is_unchanged(self):
        result = format_ai_response("just paragraph text", title="X", level=1)
        # Section title prefixed; body stays as-is.
        assert result.endswith("just paragraph text")

    def test_strips_single_top_wrapper_heading(self):
        # Regression for the user's "## contains a single ###" complaint —
        # the AI emitted a single umbrella heading ("Summary of the Text")
        # before all its real content. Pre-fix, that wrapper landed as a
        # `### Summary` orphan under the section title with everything
        # nested below it. After the strip, the real subsections sit
        # directly under the section title with no orphan in between.
        ai_text = (
            "# Summary of the Text\n\n"
            "Body paragraph.\n\n"
            "## 1) Real subsection\n\n"
            "More body.\n\n"
            "### 1.1 Deeper\n"
        )
        result = format_ai_response(ai_text, title="Introduction", level=1)
        assert "## 1⃣ Introduction" in result or "## 1️⃣ Introduction" in result
        # No `### Summary of the Text` orphan
        assert "Summary of the Text" not in result
        # Real subsections land at the next contiguous depth
        assert "### 1) Real subsection" in result
        assert "#### 1.1 Deeper" in result

    def test_keeps_wrapper_when_multiple_top_level_siblings(self):
        # Multiple headings at the AI's top depth → those are real
        # siblings, not a wrapper. Don't strip.
        ai_text = "# Foo\n\nbody\n\n# Bar\n\nbody\n"
        result = format_ai_response(ai_text, title="X", level=1)
        # Both top-level AI headings survive; both shifted to ### depth
        # (level + 2 = 3, AI min depth = 1, offset = 2).
        assert "### Foo" in result
        assert "### Bar" in result

    def test_strip_handles_wrapper_with_no_body(self):
        # Edge case — AI emits only the wrapper. After stripping, the
        # body is empty and we just get the section title.
        result = format_ai_response("# Solo Wrapper", title="X", level=1)
        assert "Solo Wrapper" not in result

    def test_strip_handles_no_headings(self):
        # Plain prose without headings → strip is a no-op. Already
        # covered by `test_text_without_headings_is_unchanged`; this is
        # an explicit assertion for the strip path.
        result = format_ai_response("just paragraph text", title="X", level=1)
        assert "just paragraph text" in result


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
