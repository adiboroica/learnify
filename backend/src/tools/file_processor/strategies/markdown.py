"""Markdown extractor — parses markdown files with embedded images."""

import base64
import ipaddress
import logging
import mimetypes
import re
import socket
from pathlib import Path
from typing import List, Tuple
from urllib.parse import urlparse

import requests

from tools.file_processor.models import FileSection, TextBlock, ImageBlock, ContentBlock, Metadata
from tools.file_processor.decorators import register_extractor
from tools.file_processor.utils import validate_max_depth, create_full_document_section

logger = logging.getLogger(__name__)

IMAGE_PATTERN = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")
IMAGE_STRIP_PATTERN = re.compile(r"!\[[^\]]*\]\([^)]+\)")
HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)

# SSRF protection — remote markdown image fetch.
_MAX_REMOTE_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
_ALLOWED_IMAGE_CONTENT_TYPES = frozenset({
    "image/png", "image/jpeg", "image/gif", "image/webp",
})


def _is_safe_remote_url(url: str) -> bool:
    """True only if every IP the URL's host resolves to is publicly routable.

    Rejects loopback, link-local, private (RFC1918), multicast, reserved,
    unspecified. Any IP in those ranges blocks the whole URL.
    """
    try:
        host = urlparse(url).hostname
        if not host:
            return False
        addr_info = socket.getaddrinfo(host, None)
        for info in addr_info:
            ip_str = info[4][0]
            ip = ipaddress.ip_address(ip_str)
            if (
                ip.is_loopback
                or ip.is_link_local
                or ip.is_private
                or ip.is_multicast
                or ip.is_reserved
                or ip.is_unspecified
            ):
                return False
        return True
    except (socket.gaierror, ValueError):
        return False


@register_extractor(".md")
class MarkdownExtractor:
    """Extractor for Markdown files."""

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.base_dir = Path(file_path).parent

    def extract_text_by_sections(
        self,
        max_depth: int = 0,
        include_images: bool = True,
        image_dpi: int = 300,
    ) -> List[FileSection]:
        validate_max_depth(max_depth)

        with open(self.file_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Build a parallel list of content blocks AND a mapping from each block
        # to its position in the original markdown text. We need the positions
        # for max_depth > 0 so we can split the block list (preserving images)
        # at heading boundaries — see audit H4.
        content_blocks, block_offsets = self._parse_content_blocks_with_offsets(
            content, include_images
        )

        if max_depth == 0:
            return create_full_document_section(content_blocks)

        return self._split_by_headings(content, content_blocks, block_offsets, max_depth)

    def _parse_content_blocks_with_offsets(
        self, content: str, include_images: bool
    ) -> Tuple[List[ContentBlock], List[int]]:
        """Parse markdown into content blocks AND record each block's start
        offset in the original markdown text.

        For ImageBlocks the offset is the position of the `!` in the markdown.
        For TextBlocks the offset is the start of the text run.
        """
        if not include_images:
            stripped = IMAGE_STRIP_PATTERN.sub("", content).strip()
            if stripped:
                return [TextBlock(text=stripped)], [0]
            return [], []

        blocks: List[ContentBlock] = []
        offsets: List[int] = []
        last_end = 0

        for match in IMAGE_PATTERN.finditer(content):
            text_before = content[last_end : match.start()].strip()
            if text_before:
                blocks.append(TextBlock(text=text_before))
                offsets.append(last_end)

            image_path = match.group(2)
            data_url = self._load_image_as_base64(image_path)
            if data_url:
                blocks.append(ImageBlock(image_url=data_url))
                offsets.append(match.start())
            else:
                blocks.append(TextBlock(text=match.group(0)))
                offsets.append(match.start())

            last_end = match.end()

        text_after = content[last_end:].strip()
        if text_after:
            blocks.append(TextBlock(text=text_after))
            offsets.append(last_end)

        return blocks, offsets

    def _load_image_as_base64(self, image_path: str) -> str | None:
        if image_path.startswith(("http://", "https://")):
            return self._load_url_image(image_path)
        else:
            return self._load_local_image(image_path)

    def _load_local_image(self, image_path: str) -> str | None:
        """Load a local image, restricted to paths inside ``base_dir``.

        Rejects:
        - Absolute paths (would escape the upload sandbox).
        - Paths containing ``..`` segments (parent traversal).
        - Paths whose resolved location escapes ``base_dir`` (symlink protection).
        """
        p = Path(image_path)
        if p.is_absolute():
            logger.warning("Rejected absolute image path: %s", image_path)
            return None
        if any(part == ".." for part in p.parts):
            logger.warning("Rejected parent-traversal image path: %s", image_path)
            return None

        full_path = (self.base_dir / image_path).resolve()
        try:
            full_path.relative_to(self.base_dir.resolve())
        except ValueError:
            logger.warning("Rejected image path outside base_dir: %s", image_path)
            return None

        if not full_path.exists():
            return None

        mime_type, _ = mimetypes.guess_type(str(full_path))
        if not mime_type or not mime_type.startswith("image/"):
            return None

        with open(full_path, "rb") as f:
            image_data = f.read()

        encoded = base64.b64encode(image_data).decode("utf-8")
        return f"data:{mime_type};base64,{encoded}"

    def _load_url_image(self, url: str) -> str | None:
        """Load a remote image with SSRF + size + content-type protection.

        Falls back to None (caller renders the markdown as text) on any
        rejection — never raises.
        """
        if not _is_safe_remote_url(url):
            logger.warning("Rejected unsafe remote image URL: %s", url)
            return None

        try:
            with requests.get(url, timeout=10, stream=True) as response:
                response.raise_for_status()

                content_type = (
                    response.headers.get("Content-Type", "").split(";")[0].strip().lower()
                )
                if content_type not in _ALLOWED_IMAGE_CONTENT_TYPES:
                    logger.warning(
                        "Rejected remote image (content-type %s): %s", content_type, url
                    )
                    return None

                cl = response.headers.get("Content-Length")
                if cl is not None:
                    try:
                        if int(cl) > _MAX_REMOTE_IMAGE_BYTES:
                            logger.warning(
                                "Rejected remote image (declared size %s): %s", cl, url
                            )
                            return None
                    except ValueError:
                        pass

                chunks: List[bytes] = []
                total = 0
                for chunk in response.iter_content(chunk_size=64 * 1024):
                    total += len(chunk)
                    if total > _MAX_REMOTE_IMAGE_BYTES:
                        logger.warning(
                            "Rejected remote image (exceeded size mid-stream): %s", url
                        )
                        return None
                    chunks.append(chunk)

                data = b"".join(chunks)
                encoded = base64.b64encode(data).decode("utf-8")
                return f"data:{content_type};base64,{encoded}"
        except requests.Timeout:
            logger.warning("Timeout loading image from URL: %s", url)
            return None
        except requests.RequestException as e:
            logger.warning("Failed to load image from URL %s: %s", url, e)
            return None

    def get_metadata(self) -> Metadata:
        with open(self.file_path, "r", encoding="utf-8") as f:
            content = f.read()

        title = None
        author = None

        if content.startswith("---"):
            end_idx = content.find("---", 3)
            if end_idx != -1:
                frontmatter = content[3:end_idx]
                for line in frontmatter.split("\n"):
                    if line.startswith("title:"):
                        title = line[6:].strip().strip("\"'")
                    elif line.startswith("author:"):
                        author = line[7:].strip().strip("\"'")

        return Metadata(title=title, author=author)

    def _split_by_headings(
        self,
        content: str,
        content_blocks: List[ContentBlock],
        block_offsets: List[int],
        max_depth: int,
    ) -> List[FileSection]:
        """Split ``content_blocks`` at heading boundaries — preserving ImageBlocks
        within each section.

        Previous versions flattened to text and rebuilt sections with TextBlock
        only, silently dropping every embedded image when max_depth > 0
        (audit H4). This version keeps the original block list and partitions
        it by markdown-text offsets.
        """
        matches = list(HEADING_PATTERN.finditer(content))
        if not matches:
            return create_full_document_section(content_blocks)

        applicable = [m for m in matches if len(m.group(1)) <= max_depth]
        if not applicable:
            return create_full_document_section(content_blocks)

        sections: List[FileSection] = []

        for i, match in enumerate(applicable):
            level = len(match.group(1))
            title = match.group(2).strip()

            content_start = match.end()
            content_end = (
                applicable[i + 1].start() if i + 1 < len(applicable) else len(content)
            )

            section_blocks = self._build_section_blocks(
                content, content_blocks, block_offsets, content_start, content_end
            )

            sections.append(
                FileSection(level=level, title=title, content=section_blocks)
            )

        return sections if sections else create_full_document_section(content_blocks)

    @staticmethod
    def _build_section_blocks(
        content: str,
        blocks: List[ContentBlock],
        offsets: List[int],
        start: int,
        end: int,
    ) -> List[ContentBlock]:
        """Build a section's content blocks for the markdown range ``[start, end)``.

        Walks the range: emits ``TextBlock`` for runs of plain text (with image
        markdown stripped), and the corresponding ``ImageBlock`` at each image
        position whose offset falls inside the range.
        """
        images_in_range = sorted(
            [
                (off, b)
                for b, off in zip(blocks, offsets)
                if isinstance(b, ImageBlock) and start <= off < end
            ],
            key=lambda x: x[0],
        )

        out: List[ContentBlock] = []
        cursor = start

        for img_off, img_block in images_in_range:
            text_between = content[cursor:img_off]
            text_clean = IMAGE_STRIP_PATTERN.sub("", text_between).strip()
            if text_clean:
                out.append(TextBlock(text=text_clean))
            out.append(img_block)

            img_match = IMAGE_PATTERN.search(content, img_off)
            cursor = img_match.end() if img_match else img_off

        text_after = content[cursor:end]
        text_clean = IMAGE_STRIP_PATTERN.sub("", text_after).strip()
        if text_clean:
            out.append(TextBlock(text=text_clean))

        return out
