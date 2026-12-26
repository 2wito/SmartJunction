import asyncio
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from threading import Lock


class ChangeNotifier:
    """Tells async subscribers that stored data changed.

    notify() may be called from any thread. Changes that arrive before a
    subscriber looks are merged into one. Works within a single process.
    """

    def __init__(self) -> None:
        self._subscribers: dict[asyncio.Event, asyncio.AbstractEventLoop] = {}
        self._lock = Lock()

    @contextmanager
    def subscribe(self) -> Iterator[asyncio.Event]:
        """Yield an event that is set on every change. The subscriber clears it."""
        changed = asyncio.Event()
        with self._lock:
            self._subscribers[changed] = asyncio.get_running_loop()
        try:
            yield changed
        finally:
            with self._lock:
                del self._subscribers[changed]

    def notify(self) -> None:
        with self._lock:
            subscribers = list(self._subscribers.items())
        for changed, loop in subscribers:
            # The loop may already be closed while the server is stopping.
            with suppress(RuntimeError):
                loop.call_soon_threadsafe(changed.set)
