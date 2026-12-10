"""Pure ASGI middleware that rejects oversized request bodies early (HTTP 413)."""
from __future__ import annotations

import json

# 20 000 characters can take up to ~120 KB as JSON (\uXXXX escapes), so 256 KB
# leaves headroom while still stopping huge uploads before they are parsed.
MAX_BODY_BYTES = 256 * 1024

_BODY = json.dumps({"detail": "Request body too large (max 256 KB)."}).encode()


class BodySizeLimitMiddleware:
    def __init__(self, app, max_bytes: int = MAX_BODY_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Fast path: honest Content-Length header.
        for name, value in scope["headers"]:
            if name == b"content-length":
                try:
                    if int(value) > self.max_bytes:
                        await self._reject(send)
                        return
                except ValueError:
                    await self._reject(send)
                    return

        # Slow path: chunked bodies or a lying Content-Length.
        received = 0
        too_large = False

        async def limited_receive():
            nonlocal received, too_large
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    too_large = True
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        response_started = False

        async def guarded_send(message):
            nonlocal response_started
            if too_large and not response_started:
                response_started = True
                await self._reject(send)
                return
            if too_large:
                return
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        await self.app(scope, limited_receive, guarded_send)

    async def _reject(self, send) -> None:
        await send({
            "type": "http.response.start",
            "status": 413,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(_BODY)).encode())],
        })
        await send({"type": "http.response.body", "body": _BODY})
