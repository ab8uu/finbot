from __future__ import annotations

from fastapi import Request

from finbot.domain.exceptions import FinBotError


async def read_limited(request: Request, limit: int, too_large: type[FinBotError]) -> bytes:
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
