"""Unit tests for markdown formatting utilities."""

from libs.markdown_formatter import format_section_title, shift_headings


class TestFormatSectionTitle:
    def test_level_1(self):
        result = format_section_title("Chapter 1", 1)
        assert result == "## 1️⃣ Chapter 1"

    def test_level_2(self):
        result = format_section_title("Section 1.1", 2)
        assert result == "### 2️⃣ Section 1.1"

    def test_level_3(self):
        result = format_section_title("Subsection", 3)
        assert result == "#### 3️⃣ Subsection"

    def test_level_4(self):
        result = format_section_title("Deep", 4)
        assert result == "##### 4️⃣ Deep"

    def test_level_5(self):
        result = format_section_title("Deeper", 5)
        assert result == "###### 5️⃣ Deeper"

    def test_level_6(self):
        result = format_section_title("Deepest", 6)
        assert result == "####### 6️⃣ Deepest"

    def test_level_beyond_6_no_emoji(self):
        result = format_section_title("Too Deep", 7)
        assert result == "########  Too Deep"


class TestShiftHeadings:
    def test_shift_by_1(self):
        result = shift_headings("# Title\n\nContent", 1)
        assert result == "## Title\n\nContent"

    def test_shift_by_2(self):
        result = shift_headings("# Title\n\n## Sub", 2)
        assert result == "### Title\n\n#### Sub"

    def test_shift_by_3(self):
        result = shift_headings("# Top\n\n## Middle", 3)
        assert result == "#### Top\n\n##### Middle"

    def test_caps_at_h6(self):
        result = shift_headings("##### Deep", 5)
        assert result == "###### Deep"

    def test_already_h6_stays_h6(self):
        result = shift_headings("###### Max", 2)
        assert result == "###### Max"

    def test_no_headings(self):
        text = "Just plain text\n\nWith paragraphs."
        assert shift_headings(text, 2) == text

    def test_preserves_non_heading_hashes(self):
        text = "Use C# for development"
        assert shift_headings(text, 2) == text

    def test_multiple_headings(self):
        text = "# First\n\nContent\n\n## Second\n\nMore\n\n### Third"
        result = shift_headings(text, 1)
        assert "## First" in result
        assert "### Second" in result
        assert "#### Third" in result

    def test_empty_string(self):
        assert shift_headings("", 2) == ""

    def test_heading_at_start_of_line_only(self):
        text = "Some text with # in it\n# Real Heading"
        result = shift_headings(text, 1)
        assert "Some text with # in it" in result
        assert "## Real Heading" in result

    def test_negative_offset_shifts_up(self):
        # The auto-normalize path in format_ai_response can produce a
        # negative offset when the AI overshoots — the shift must work.
        result = shift_headings("### Foo\n\n#### Bar", -1)
        assert result == "## Foo\n\n### Bar"

    def test_negative_offset_clamps_floor_at_h1(self):
        # A large negative shift must never produce zero-hash "headings"
        # — that would silently corrupt the markdown body.
        result = shift_headings("## Foo\n\n# Bar", -5)
        assert result == "# Foo\n\n# Bar"
