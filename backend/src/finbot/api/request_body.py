"""Reading an uploaded file from the raw request body, refusing it once it is too large.

Uploads (documents and record files) are the raw body rather than multipart,
because Starlette spools multipart parts over 1 MB to a temporary file and
the plaintext must never touch disk. The limit is enforced while reading, so
an oversized body is never held in memory in full.
"""

from __future__ import annotations

from fastapi import Request

from finbot.domain.exceptions import FinBotError


async def read_limited(request: Request, limit: int, too_large: type[FinBotError]) -> bytes:
    """The body, or ``too_large`` raised as soon as it passes ``limit`` bytes."""
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > limit:
        raise too_large(f"body exceeds {limit} bytes")
    chunks: list[bytes] = []
    received = 0
    async for chunk in request.stream():
        received += len(chunk)
        if received > limit:
            raise too_large(f"body exceeds {limit} bytes")
        chunks.append(chunk)
    return b"".join(chunks)
