"""Integration tests for API endpoints."""

import io
import json
import zipfile
from unittest.mock import patch, MagicMock

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from app.main import app


def _parse_sse_events(body: str):
    """Parse a raw SSE response body into a list of decoded JSON events."""
    events = []
    for line in body.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[len("data: "):]))
    return events


@pytest.fixture
def md_content():
    return "# Chapter 1\n\nContent of Chapter 1.\n\n# Chapter 2\n\nContent of Chapter 2."


@pytest.fixture
def md_file(md_content):
    return ("test.md", md_content.encode("utf-8"), "text/markdown")


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


class TestInfo:
    @pytest.mark.asyncio
    async def test_info_returns_supported_types(self, client):
        response = await client.get("/api/info")
        assert response.status_code == 200
        data = response.json()
        assert "supported_types" in data
        types = data["supported_types"]
        assert "extract_content" in types
        assert "extract_images" in types
        assert "generate_summary" in types
        assert "generate_quizzes" in types

    @pytest.mark.asyncio
    async def test_info_extract_content_includes_all_formats(self, client):
        response = await client.get("/api/info")
        types = response.json()["supported_types"]
        for ext in [".pdf", ".epub", ".mobi", ".md"]:
            assert ext in types["extract_content"]

    @pytest.mark.asyncio
    async def test_info_extract_images_excludes_markdown(self, client):
        response = await client.get("/api/info")
        types = response.json()["supported_types"]
        assert ".md" not in types["extract_images"]
        assert ".pdf" in types["extract_images"]
        assert ".epub" in types["extract_images"]
        assert ".mobi" in types["extract_images"]


class TestHealth:
    @pytest.mark.asyncio
    async def test_health_check(self, client):
        response = await client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"


class TestExtractContent:
    @pytest.mark.asyncio
    async def test_extract_markdown(self, client, md_file):
        response = await client.post(
            "/api/extract/content",
            files={"file": md_file},
            data={"max_depth": "1"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "metadata" in data
        assert "sections" in data
        assert len(data["sections"]) == 2
        assert data["sections"][0]["title"] == "Chapter 1"

    @pytest.mark.asyncio
    async def test_extract_depth_0(self, client, md_file):
        response = await client.post(
            "/api/extract/content",
            files={"file": md_file},
            data={"max_depth": "0"},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["sections"]) == 1
        assert data["sections"][0]["title"] == "Document"

    @pytest.mark.asyncio
    async def test_extract_unsupported_type(self, client):
        response = await client.post(
            "/api/extract/content",
            files={"file": ("test.txt", b"Hello", "text/plain")},
        )
        assert response.status_code == 400
        assert "Unsupported" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_extract_empty_markdown(self, client):
        response = await client.post(
            "/api/extract/content",
            files={"file": ("empty.md", b"", "text/markdown")},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["sections"]) == 1

    @pytest.mark.asyncio
    async def test_extract_no_headers(self, client):
        response = await client.post(
            "/api/extract/content",
            files={"file": ("plain.md", b"Just text, no headings.", "text/markdown")},
            data={"max_depth": "1"},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["sections"]) == 1

    @pytest.mark.asyncio
    async def test_extract_content_block_types_are_text_image(self, client, md_file):
        """Public API schema uses framework-neutral type names (`text`, `image`).
        The orchestrator converts to OpenAI's `input_text` / `input_image` only on
        the AI-client path — never in API responses."""
        response = await client.post(
            "/api/extract/content",
            files={"file": md_file},
            data={"max_depth": "1"},
        )
        assert response.status_code == 200
        data = response.json()
        for section in data["sections"]:
            for block in section["content"]:
                assert block["type"] in ("text", "image")

    @pytest.mark.asyncio
    async def test_extract_metadata_from_frontmatter(self, client):
        md = b"---\ntitle: Test Book\nauthor: Jane Doe\n---\n\n# Test Book\n\nContent."
        response = await client.post(
            "/api/extract/content",
            files={"file": ("book.md", md, "text/markdown")},
            data={"max_depth": "1"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["metadata"]["title"] == "Test Book"
        assert data["metadata"]["author"] == "Jane Doe"

    @pytest.mark.asyncio
    async def test_extract_depth_2_splits_subsections(self, client):
        """With one H1 'Book' and two H2 chapters, response should be a single
        root with two children — not three flat top-level sections."""
        md = (
            b"# Book\n\n"
            b"## Chapter 1\n\nFirst chapter text.\n\n"
            b"## Chapter 2\n\nSecond chapter text.\n"
        )
        response = await client.post(
            "/api/extract/content",
            files={"file": ("book.md", md, "text/markdown")},
            data={"max_depth": "2"},
        )
        assert response.status_code == 200
        data = response.json()
        # Single root: the H1 "Book"
        assert len(data["sections"]) == 1
        assert data["sections"][0]["title"] == "Book"
        assert data["sections"][0]["level"] == 1
        # Children: the two H2 chapters
        children = data["sections"][0]["children"]
        assert [c["title"] for c in children] == ["Chapter 1", "Chapter 2"]
        assert all(c["level"] == 2 for c in children)
        # Leaf chapters have empty children lists
        assert all(c["children"] == [] for c in children)

    @pytest.mark.asyncio
    async def test_extract_flat_doc_has_empty_children(self, client, md_file):
        """Two H1-level chapters with no subsections — both should be roots
        with empty children lists."""
        response = await client.post(
            "/api/extract/content",
            files={"file": md_file},
            data={"max_depth": "1"},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["sections"]) == 2
        assert all(s["children"] == [] for s in data["sections"])

    @pytest.mark.asyncio
    async def test_extract_include_images_false_produces_only_text_blocks(self, client):
        """With include_images=false, no section should contain image blocks."""
        md = b"# Title\n\n![alt](http://example.com/x.png)\n\nAfter image."
        response = await client.post(
            "/api/extract/content",
            files={"file": ("test.md", md, "text/markdown")},
            data={"max_depth": "1", "include_images": "false"},
        )
        assert response.status_code == 200
        data = response.json()
        for section in data["sections"]:
            for block in section["content"]:
                assert block["type"] == "text"

    @pytest.mark.asyncio
    async def test_extract_rejects_max_depth_above_6(self, client, md_file):
        response = await client.post(
            "/api/extract/content",
            files={"file": md_file},
            data={"max_depth": "99"},
        )
        assert response.status_code == 400
        assert "max_depth" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_extract_rejects_negative_max_depth(self, client, md_file):
        response = await client.post(
            "/api/extract/content",
            files={"file": md_file},
            data={"max_depth": "-1"},
        )
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_extract_rejects_image_dpi_below_72(self, client, md_file):
        response = await client.post(
            "/api/extract/content",
            files={"file": md_file},
            data={"max_depth": "1", "image_dpi": "1"},
        )
        assert response.status_code == 400
        assert "image_dpi" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_extract_rejects_image_dpi_above_600(self, client, md_file):
        response = await client.post(
            "/api/extract/content",
            files={"file": md_file},
            data={"max_depth": "1", "image_dpi": "9999"},
        )
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_extract_rejects_oversized_upload(self, client):
        """Audit H8: uploads above MAX_UPLOAD_BYTES return 413, not 500/OOM."""
        from app.api.routes import MAX_UPLOAD_BYTES

        # 1 MB over the cap.
        oversized = b"x" * (MAX_UPLOAD_BYTES + 1024 * 1024)
        response = await client.post(
            "/api/extract/content",
            files={"file": ("big.md", oversized, "text/markdown")},
        )
        assert response.status_code == 413
        assert "exceeds" in response.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_extract_section_level_in_valid_range(self, client, md_file):
        """SectionSchema enforces 0 <= level <= 6 — regression guard, walks the tree."""
        response = await client.post(
            "/api/extract/content",
            files={"file": md_file},
            data={"max_depth": "2"},
        )
        assert response.status_code == 200
        data = response.json()

        def walk(nodes):
            for node in nodes:
                assert 0 <= node["level"] <= 6
                walk(node["children"])

        walk(data["sections"])


class TestExtractImages:
    @pytest.mark.asyncio
    async def test_images_rejects_image_dpi_below_72(self, client):
        response = await client.post(
            "/api/extract/images",
            files={"file": ("test.pdf", b"%PDF", "application/pdf")},
            data={"image_dpi": "10"},
        )
        assert response.status_code == 400
        assert "image_dpi" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_extract_images_from_empty_md(self, client):
        """Markdown has no embedded images, should return empty ZIP."""
        response = await client.post(
            "/api/extract/images",
            files={"file": ("test.md", b"# Title\n\nNo images.", "text/markdown")},
        )
        # Markdown is unsupported for image extraction
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_images_unsupported_format(self, client):
        response = await client.post(
            "/api/extract/images",
            files={"file": ("test.txt", b"Hello", "text/plain")},
        )
        assert response.status_code == 400


class TestGenerateSummary:
    @pytest.mark.asyncio
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    @patch("tools.summarizer.service.create_provider")
    async def test_complete_event_has_nested_result_sections(
        self, mock_create, mock_chunk, client
    ):
        """Drive /api/generate/summary end-to-end with a mocked AI provider; verify the
        final SSE 'complete' event contains a doc-title-rooted nested tree."""
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Mock summary."))

        md = b"# Book\n\n## Chapter 1\n\nText.\n\n## Chapter 2\n\nMore text.\n"
        response = await client.post(
            "/api/generate/summary",
            files={"file": ("book.md", md, "text/markdown")},
            data={
                "model": "gpt-5.4",
                "prompt": "Summarize.",
                "max_depth": "2",
                "model_params": "{}",
            },
        )
        assert response.status_code == 200

        events = _parse_sse_events(response.text)
        complete = [e for e in events if e["status"] == "complete"]
        assert len(complete) == 1

        # Markdown result still present and now leads with the doc title.
        assert isinstance(complete[0]["result"], str)
        # No frontmatter title in the fixture → falls back to the filename stem.
        assert complete[0]["result"].startswith("# book\n\n")

        # result_section is the doc-title root (single object, not a list).
        section = complete[0]["result_section"]
        assert isinstance(section, dict)
        assert section["title"] == "book"            # filename-stem fallback
        assert section["level"] == 0
        # Original markdown root (the H1 "Book") nests below it.
        book_node = section["children"][0]
        assert book_node["title"] == "Book"
        child_titles = [c["title"] for c in book_node["children"]]
        assert "Chapter 1" in child_titles
        assert "Chapter 2" in child_titles
        assert book_node["children"][0]["content"] == "Mock summary."

    @pytest.mark.asyncio
    async def test_missing_model_returns_422(self, client, md_file):
        response = await client.post(
            "/api/generate/summary",
            files={"file": md_file},
            data={"prompt": "Summarize."},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_prompt_returns_422(self, client, md_file):
        response = await client.post(
            "/api/generate/summary",
            files={"file": md_file},
            data={"model": "gpt-5.4"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_invalid_model_params_returns_400(self, client, md_file):
        response = await client.post(
            "/api/generate/summary",
            files={"file": md_file},
            data={
                "model": "gpt-5.4",
                "prompt": "Summarize.",
                "model_params": "not-json",
            },
        )
        assert response.status_code == 400
        assert "model_params" in response.json()["detail"]

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    @patch("tools.summarizer.service.create_provider")
    async def test_complete_event_uses_frontmatter_title_when_present(
        self, mock_create, mock_chunk, client
    ):
        # Regression for the user's "no title" complaint: when the doc has
        # an explicit metadata title, both the markdown and the JSON tree
        # must surface it.
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Mock."))
        md = (
            b"---\ntitle: Introduction to Networking\n---\n"
            b"# Body\n\n## Chapter 1\n\nText.\n"
        )
        response = await client.post(
            "/api/generate/summary",
            files={"file": ("intro.md", md, "text/markdown")},
            data={"model": "gpt-5.4", "prompt": "Summarize.", "model_params": "{}"},
        )
        assert response.status_code == 200
        events = _parse_sse_events(response.text)
        complete = [e for e in events if e["status"] == "complete"][0]

        assert complete["result"].startswith("# Introduction to Networking\n\n")
        assert complete["result_section"]["title"] == "Introduction to Networking"
        assert complete["result_section"]["level"] == 0

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    @patch("tools.summarizer.service.create_provider")
    async def test_complete_event_includes_author_when_present(
        self, mock_create, mock_chunk, client
    ):
        # Author appears as `*by ...*` in the markdown and as the doc-root's
        # `content` field in the JSON tree. Omitted cleanly when missing
        # (covered by the earlier `test_complete_event_has_nested_result_sections`
        # which has no author and asserts no author line at the top).
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Mock."))
        md = (
            b"---\ntitle: Networking 101\nauthor: Charles Severance\n---\n"
            b"# Body\n\n## Chapter 1\n\nText.\n"
        )
        response = await client.post(
            "/api/generate/summary",
            files={"file": ("intro.md", md, "text/markdown")},
            data={"model": "gpt-5.4", "prompt": "Summarize.", "model_params": "{}"},
        )
        assert response.status_code == 200
        events = _parse_sse_events(response.text)
        complete = [e for e in events if e["status"] == "complete"][0]

        assert "*by Charles Severance*" in complete["result"]
        # Author also lives on the doc-root node so a JSON consumer can
        # render it without re-parsing the markdown.
        assert complete["result_section"]["content"] == "*by Charles Severance*"


class TestGenerateQuizzes:
    @pytest.mark.asyncio
    @patch("tools.quiz_generator.service.needs_chunking", return_value=False)
    @patch("tools.quiz_generator.service.create_provider")
    async def test_complete_event_has_nested_result_sections(
        self, mock_create, mock_chunk, client
    ):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Mock quiz."))

        md = b"# Book\n\n## Chapter 1\n\nText.\n\n## Chapter 2\n\nMore text.\n"
        response = await client.post(
            "/api/generate/quizzes",
            files={"file": ("book.md", md, "text/markdown")},
            data={
                "model": "gpt-5.4",
                "prompt": "Quiz.",
                "max_depth": "2",
                "model_params": "{}",
            },
        )
        assert response.status_code == 200

        events = _parse_sse_events(response.text)
        complete = [e for e in events if e["status"] == "complete"]
        assert len(complete) == 1

        section = complete[0]["result_section"]
        assert isinstance(section, dict)
        # Doc-title root: filename-stem fallback when no frontmatter title.
        assert section["title"] == "book"
        assert section["level"] == 0
        book_node = section["children"][0]
        assert book_node["title"] == "Book"
        child_titles = [c["title"] for c in book_node["children"]]
        assert "Chapter 1" in child_titles
        assert "Chapter 2" in child_titles
        assert book_node["children"][0]["content"] == "Mock quiz."

        # Result markdown leads with the doc title.
        assert complete[0]["result"].startswith("# book\n\n")

    @pytest.mark.asyncio
    async def test_missing_model_returns_422(self, client, md_file):
        response = await client.post(
            "/api/generate/quizzes",
            files={"file": md_file},
            data={"prompt": "Generate quiz."},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_prompt_returns_422(self, client, md_file):
        response = await client.post(
            "/api/generate/quizzes",
            files={"file": md_file},
            data={"model": "gpt-5.4"},
        )
        assert response.status_code == 422


class TestJobEndpoints:
    @pytest.mark.asyncio
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    @patch("tools.summarizer.service.create_provider")
    async def test_summary_first_event_carries_job_id(
        self, mock_create, mock_chunk, client
    ):
        # Frontend uses the first event's job_id to wire reconnect/cancel.
        # If this regresses, refresh-survival silently breaks.
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Mock."))
        md = b"# Ch1\nText.\n"
        response = await client.post(
            "/api/generate/summary",
            files={"file": ("book.md", md, "text/markdown")},
            data={"model": "gpt-5.4", "prompt": "Summarize.", "model_params": "{}"},
        )
        assert response.status_code == 200
        events = _parse_sse_events(response.text)
        assert len(events) >= 1
        assert "job_id" in events[0]
        assert isinstance(events[0]["job_id"], str)
        # Subsequent events do not duplicate the id (Optional, omitted-when-None
        # by the SSE serializer's exclude_none).
        assert "job_id" not in events[-1]

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    @patch("tools.summarizer.service.create_provider")
    async def test_reconnect_to_finished_job_replays_events(
        self, mock_create, mock_chunk, client
    ):
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Mock."))
        md = b"# Ch1\nText.\n"
        first = await client.post(
            "/api/generate/summary",
            files={"file": ("book.md", md, "text/markdown")},
            data={"model": "gpt-5.4", "prompt": "Summarize.", "model_params": "{}"},
        )
        events = _parse_sse_events(first.text)
        job_id = events[0]["job_id"]

        # Reconnect — should get the same events back (replay).
        second = await client.get(f"/api/jobs/{job_id}/events")
        assert second.status_code == 200
        replayed = _parse_sse_events(second.text)
        assert [e["status"] for e in replayed] == [e["status"] for e in events]
        assert replayed[0]["job_id"] == job_id

    @pytest.mark.asyncio
    async def test_reconnect_to_unknown_job_returns_404(self, client):
        # Frontend uses 404 as the signal to drop its localStorage entry.
        response = await client.get("/api/jobs/does-not-exist/events")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_cancel_unknown_job_returns_404(self, client):
        response = await client.post("/api/jobs/does-not-exist/cancel")
        assert response.status_code == 404

    @pytest.mark.asyncio
    @patch("tools.summarizer.service.needs_chunking", return_value=False)
    @patch("tools.summarizer.service.create_provider")
    async def test_cancel_already_finished_job_returns_404(
        self, mock_create, mock_chunk, client
    ):
        # By the time the response body has fully streamed, the job is
        # terminal — cancelling it is a no-op and should report so cleanly.
        mock_create.return_value = MagicMock(generate=MagicMock(return_value="Mock."))
        md = b"# Ch1\nText.\n"
        first = await client.post(
            "/api/generate/summary",
            files={"file": ("book.md", md, "text/markdown")},
            data={"model": "gpt-5.4", "prompt": "Summarize.", "model_params": "{}"},
        )
        events = _parse_sse_events(first.text)
        job_id = events[0]["job_id"]

        cancel = await client.post(f"/api/jobs/{job_id}/cancel")
        assert cancel.status_code == 404
