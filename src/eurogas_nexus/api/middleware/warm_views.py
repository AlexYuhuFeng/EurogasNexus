"""A successful write through the API makes the warm views due (``application/warm_views``).

Any POST, PUT, PATCH or DELETE under ``/api/`` that answers below 400 and is not a pure
computation (``COMPUTE_ONLY_PATHS``) counts: every kept view is refreshed before it is
fresh again, and the writer's own views (its own, and those it shares with readers of the same
scope) are recomputed before they are served at all.
"""

from __future__ import annotations

from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from eurogas_nexus.application.warm_views import COMPUTE_ONLY_PATHS, scope_owner, views

_READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


class WarmViewWriteMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = str(scope.get("path", ""))
        if (
            scope["type"] != "http"
            or scope.get("method", "GET") in _READ_METHODS
            or not path.startswith("/api/")
            or any(marker in path for marker in COMPUTE_ONLY_PATHS)
        ):
            await self.app(scope, receive, send)
            return

        async def invalidate_before_response(message: Message) -> None:
            if message["type"] == "http.response.start" and message["status"] < 400:
                identity = (scope.get("state") or {}).get("identity")
                # A client can re-read as soon as it sees the response. Publish the
                # write signal first, and keep shared cache I/O off the event loop.
                await run_in_threadpool(
                    views().note_write,
                    getattr(identity, "principal_id", None),
                    scope_owner(identity) if identity is not None else None,
                )
            await send(message)

        await self.app(scope, receive, invalidate_before_response)
