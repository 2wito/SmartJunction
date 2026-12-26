from collections import defaultdict
from collections.abc import Callable
from typing import Any


class EventBus:
    """Calls subscribers immediately, on the publisher's thread.

    A subscriber's error reaches the publisher, so an open transaction is
    rolled back.
    """

    def __init__(self) -> None:
        self._handlers: dict[type, list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe[E](self, event_type: type[E], handler: Callable[[E], None]) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: object) -> None:
        for handler in self._handlers.get(type(event), []):
            handler(event)
