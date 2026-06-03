"""Core image extraction logic for all supported formats."""

import io
import os
import zipfile
from typing import List, Tuple

import pymupdf
from ebooklib import epub, ITEM_IMAGE


SUPPORTED_EXTENSIONS = [".epub", ".mobi", ".pdf"]
_ZIP_ENTRY_DATE_TIME = (1980, 1, 1, 0, 0, 0)


def get_supported_extensions() -> list[str]:
    """Get sorted list of supported file extensions for image extraction."""
    return sorted(SUPPORTED_EXTENSIONS)


def extract_images(file_path: str, image_dpi: int = 300) -> bytes:
    """Extract all images from a document and return as a ZIP archive.

    Args:
        file_path: Path to the document file.
        image_dpi: DPI for rasterized images (PDF/MOBI only, ignored for EPUB).

    Returns:
        ZIP file contents as bytes.

    Raises:
        ValueError: If the file format is not supported.
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(
            f"Unsupported file type: {ext}. Supported types: {supported}"
        )

    if ext in (".pdf", ".mobi"):
        images = _extract_from_pymupdf(file_path, image_dpi)
    elif ext == ".epub":
        images = _extract_from_epub(file_path)

    return _create_zip(images)


def _extract_from_pymupdf(file_path: str, dpi: int) -> List[Tuple[bytes, str]]:
    """Extract images from PDF/MOBI using PyMuPDF.

    Returns list of (image_bytes, extension) tuples. ``doc`` is closed in a
    finally block so an exception during page iteration doesn't leak the
    handle (audit L1).
    """
    doc = pymupdf.open(file_path)
    try:
        images = []

        for page_num in range(len(doc)):
            page = doc[page_num]
            image_list = page.get_images(full=True)

            for img_index, img_info in enumerate(image_list):
                xref = img_info[0]
                base_image = doc.extract_image(xref)
                image_bytes = base_image["image"]
                image_ext = base_image["ext"]
                images.append((image_bytes, image_ext))

        return images
    finally:
        doc.close()


def _extract_from_epub(file_path: str) -> List[Tuple[bytes, str]]:
    """Extract images from EPUB using ebooklib.

    Returns list of (image_bytes, extension) tuples.
    """
    book = epub.read_epub(file_path)
    images = []

    for item in book.get_items_of_type(ITEM_IMAGE):
        mime = item.media_type
        ext = _mime_to_ext(mime)
        images.append((item.content, ext))

    return images


def _mime_to_ext(mime_type: str) -> str:
    """Convert MIME type to file extension."""
    mapping = {
        "image/png": "png",
        "image/jpeg": "jpg",
        "image/gif": "gif",
        "image/svg+xml": "svg",
        "image/webp": "webp",
        "image/bmp": "bmp",
        "image/tiff": "tiff",
    }
    return mapping.get(mime_type, "png")


def _create_zip(images: List[Tuple[bytes, str]]) -> bytes:
    """Package images into a ZIP archive with zero-padded names.

    Args:
        images: List of (image_bytes, extension) tuples.

    Returns:
        ZIP file contents as bytes.
    """
    buf = io.BytesIO()

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        if not images:
            pass  # Return empty ZIP
        else:
            pad_width = len(str(len(images)))
            for i, (image_bytes, ext) in enumerate(images, 1):
                filename = f"{str(i).zfill(pad_width)}.{ext}"
                info = zipfile.ZipInfo(filename, date_time=_ZIP_ENTRY_DATE_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                zf.writestr(info, image_bytes)

    return buf.getvalue()
