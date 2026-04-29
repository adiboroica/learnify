"""Server-Sent Events (SSE) utilities."""

import json
from typing import AsyncGenerator

from fastapi.responses import StreamingResponse

from app.schemas.common import ProgressUpdate


async def sse_generator(updates: AsyncGenerator[ProgressUpdate, None]):
    """Convert progress updates to SSE format."""
    async for update in updates:
        event_data = update.model_dump(exclude_none=True)
        yield f"data: {json.dumps(event_data)}\n\n"


def create_sse_response(updates: AsyncGenerator[ProgressUpdate, None]) -> StreamingResponse:
    """Create an SSE StreamingResponse from progress updates."""
    return StreamingResponse(
        sse_generator(updates),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
