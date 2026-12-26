import asyncio
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.responses import StreamingResponse

from smart_junctions.shared.change_notifier import ChangeNotifier

KEEP_ALIVE_SECONDS = 15
CHANGED = "data: changed\n\n"


async def change_stream(notifier: ChangeNotifier) -> AsyncIterator[str]:
    """Send a Server-Sent Event on connection and after every change."""
    with notifier.subscribe() as changed:
        # The browser reconnects 2 seconds after losing the connection.
        yield f"retry: 2000\n{CHANGED}"
        while True:
            try:
                async with asyncio.timeout(KEEP_ALIVE_SECONDS):
                    await changed.wait()
            except TimeoutError:
                yield ": keep-alive\n\n"
                continue
            changed.clear()
            yield CHANGED


def add_events(app: FastAPI, notifier: ChangeNotifier) -> None:
    @app.get("/events", tags=["events"], response_class=StreamingResponse)
    async def events() -> StreamingResponse:
        """Stream a message whenever intersections or alerts change."""
        return StreamingResponse(
            change_stream(notifier),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store"},
        )
