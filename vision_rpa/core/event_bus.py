from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

from vision_rpa.core.events import Event


Subscriber = Callable[[Event], Awaitable[None]]


class EventBus:
    def __init__(self) -> None:
        self._subscribers: list[Subscriber] = []
        self._lock = asyncio.Lock()

    async def subscribe(self, callback: Subscriber) -> None:
        async with self._lock:
            self._subscribers.append(callback)

    async def publish(self, event: Event) -> None:
        async with self._lock:
            subscribers = list(self._subscribers)
        if not subscribers:
            return
        await asyncio.gather(*(subscriber(event) for subscriber in subscribers), return_exceptions=True)
