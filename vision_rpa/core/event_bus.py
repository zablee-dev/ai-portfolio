"""Enhanced event bus with topic filtering, ring-buffer history, and middleware."""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import Awaitable, Callable
from typing import Any

from vision_rpa.core.events import Event

logger = logging.getLogger(__name__)

Subscriber = Callable[[Event], Awaitable[None]]
Middleware = Callable[[Event], Awaitable[Event | None]]


class EventBus:
    """Async event bus with filtering, history, and middleware support.

    Features:
        - **Topic filtering** — subscribers can specify which event types
          they want to receive.
        - **Ring-buffer history** — the last *N* events are kept for replay
          and the ``/api/events/history`` endpoint.
        - **Middleware pipeline** — pre-publish hooks for logging, metrics
          aggregation, tracing, etc.
    """

    def __init__(self, history_size: int = 1000) -> None:
        self._subscribers: list[tuple[Subscriber, set[str] | None]] = []
        self._middleware: list[Middleware] = []
        self._history: deque[dict[str, Any]] = deque(maxlen=history_size)
        self._lock = asyncio.Lock()

    # -- subscribe / unsubscribe -----------------------------------------------

    async def subscribe(
        self,
        callback: Subscriber,
        event_types: set[str] | None = None,
    ) -> None:
        """Register *callback*.

        If *event_types* is ``None`` the subscriber receives **all** events.
        Otherwise it is a set of ``EventType.value`` strings to filter on.
        """
        async with self._lock:
            self._subscribers.append((callback, event_types))

    async def unsubscribe(self, callback: Subscriber) -> None:
        async with self._lock:
            self._subscribers = [(cb, t) for cb, t in self._subscribers if cb is not callback]

    # -- middleware ------------------------------------------------------------

    def add_middleware(self, middleware: Middleware) -> None:
        """Add a middleware that runs **before** each publish.

        A middleware receives the event and may:
        - Return the (possibly modified) event to continue the pipeline.
        - Return ``None`` to suppress the event entirely.
        """
        self._middleware.append(middleware)

    # -- publish ---------------------------------------------------------------

    async def publish(self, event: Event) -> None:
        """Push *event* through middleware, then broadcast to matching subscribers."""
        # Run middleware pipeline
        current: Event | None = event
        for mw in self._middleware:
            try:
                current = await mw(current)  # type: ignore[arg-type]
            except Exception:
                logger.exception("Middleware error")
            if current is None:
                return  # event suppressed

        # Store in history
        self._history.append(current.to_dict())

        # Broadcast
        async with self._lock:
            subscribers = list(self._subscribers)

        if not subscribers:
            return

        tasks = []
        for callback, topics in subscribers:
            if topics is None or current.event_type in topics:
                tasks.append(callback(current))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    # -- history ---------------------------------------------------------------

    def get_history(self, limit: int | None = None, event_type: str | None = None) -> list[dict[str, Any]]:
        """Return recent events, optionally filtered by *event_type*."""
        items = list(self._history)
        if event_type is not None:
            items = [e for e in items if e.get("event_type") == event_type]
        if limit is not None:
            items = items[-limit:]
        return items

    def clear_history(self) -> None:
        self._history.clear()

    @property
    def history_size(self) -> int:
        return len(self._history)
