"""FastAPI route handlers."""

import asyncio
import json

from fastapi import APIRouter, File, Form, UploadFile, HTTPException
from fastapi.responses import Response

from app.api.sse import create_sse_response
from app.orchestrator import extract_document, summarize_document, generate_quiz, extract_images
from app.schemas.extract import ExtractResponse
from tools.file_processor import get_supported_extensions as fp_extensions
from tools.image_extractor import get_supported_extensions as ie_extensions

router = APIRouter(prefix="/api")

# Input bounds — kept here (not in schemas) because Form() does not accept
# Pydantic Field constraints. Mirror these in any future schema.
MAX_DEPTH_RANGE = (0, 6)        # inclusive
IMAGE_DPI_RANGE = (72, 600)     # inclusive


def _validate_max_depth(max_depth: int) -> None:
    lo, hi = MAX_DEPTH_RANGE
    if not lo <= max_depth <= hi:
        raise HTTPException(
            status_code=400,
            detail=f"max_depth must be between {lo} and {hi}, got {max_depth}",
        )


def _validate_image_dpi(image_dpi: int) -> None:
    lo, hi = IMAGE_DPI_RANGE
    if not lo <= image_dpi <= hi:
        raise HTTPException(
            status_code=400,
            detail=f"image_dpi must be between {lo} and {hi}, got {image_dpi}",
        )


# Upload size cap — keeps a malicious 10 GB POST from OOM-ing the backend
# (audit H8). Streamed enforcement so we abort before reading the full body.
MAX_UPLOAD_BYTES = 100 * 1024 * 1024  # 100 MB
_UPLOAD_READ_CHUNK = 1024 * 1024      # 1 MB


async def _read_upload_capped(file: UploadFile) -> bytes:
    """Read an UploadFile into memory with a hard size cap.

    Streams the body via `await file.read(chunk_size)` and aborts with a
    413 if total read bytes exceed `MAX_UPLOAD_BYTES`. Returns the full
    bytes once the body has finished within the cap.
    """
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(_UPLOAD_READ_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=(
                    f"Uploaded file exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit"
                ),
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("/health")
async def health():
    """Health check."""
    return {"status": "healthy"}


@router.get("/info")
async def info():
    """Return supported file types per feature."""
    doc_types = fp_extensions()
    img_types = ie_extensions()
    return {
        "supported_types": {
            "extract_content": doc_types,
            "extract_images": img_types,
            "generate_summary": doc_types,
            "generate_quizzes": doc_types,
        }
    }


@router.post("/extract/content", response_model=ExtractResponse)
async def extract_content(
    file: UploadFile = File(...),
    max_depth: int = Form(default=1),
    include_images: bool = Form(default=True),
    image_dpi: int = Form(default=300),
):
    """Upload a document and get structured JSON."""
    _validate_max_depth(max_depth)
    _validate_image_dpi(image_dpi)
    file_bytes = await _read_upload_capped(file)
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    try:
        return await asyncio.to_thread(
            extract_document,
            file_bytes=file_bytes,
            filename=file.filename,
            max_depth=max_depth,
            include_images=include_images,
            image_dpi=image_dpi,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/generate/summary")
async def generate_summary(
    file: UploadFile = File(...),
    model: str = Form(...),
    prompt: str = Form(...),
    max_depth: int = Form(default=1),
    include_images: bool = Form(default=True),
    image_dpi: int = Form(default=300),
    model_params: str = Form(default="{}"),
):
    """Upload a document and summarize it (SSE stream)."""
    _validate_max_depth(max_depth)
    _validate_image_dpi(image_dpi)
    file_bytes = await _read_upload_capped(file)
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    try:
        params = json.loads(model_params)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="model_params must be valid JSON")

    try:
        updates = summarize_document(
            file_bytes=file_bytes,
            filename=file.filename,
            model=model,
            prompt=prompt,
            max_depth=max_depth,
            include_images=include_images,
            image_dpi=image_dpi,
            model_params=params,
        )
        return create_sse_response(updates)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/generate/quizzes")
async def generate_quizzes(
    file: UploadFile = File(...),
    model: str = Form(...),
    prompt: str = Form(...),
    max_depth: int = Form(default=1),
    include_images: bool = Form(default=True),
    image_dpi: int = Form(default=300),
    model_params: str = Form(default="{}"),
):
    """Upload a document and generate quizzes (SSE stream)."""
    _validate_max_depth(max_depth)
    _validate_image_dpi(image_dpi)
    file_bytes = await _read_upload_capped(file)
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    try:
        params = json.loads(model_params)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="model_params must be valid JSON")

    try:
        updates = generate_quiz(
            file_bytes=file_bytes,
            filename=file.filename,
            model=model,
            prompt=prompt,
            max_depth=max_depth,
            include_images=include_images,
            image_dpi=image_dpi,
            model_params=params,
        )
        return create_sse_response(updates)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/extract/images")
async def extract_images_endpoint(
    file: UploadFile = File(...),
    image_dpi: int = Form(default=300),
):
    """Extract all images from a document as a ZIP archive."""
    _validate_image_dpi(image_dpi)
    file_bytes = await _read_upload_capped(file)
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    try:
        zip_bytes = await asyncio.to_thread(
            extract_images,
            file_bytes=file_bytes,
            filename=file.filename,
            image_dpi=image_dpi,
        )

        stem = file.filename.rsplit(".", 1)[0] if "." in file.filename else file.filename
        return Response(
            content=zip_bytes,
            media_type="application/zip",
            headers={
                "Content-Disposition": f'attachment; filename="{stem}_images.zip"'
            },
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
