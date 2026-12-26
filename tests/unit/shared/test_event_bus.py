from datetime import UTC, datetime

import pytest

from smart_junctions.shared.event_bus import EventBus
from smart_junctions.shared.events import TrafficBecameHigh

EVENT = TrafficBecameHigh(1, datetime(2026, 1, 1, tzinfo=UTC))


def test_publish_calls_every_subscriber_of_that_event_type():
    bus = EventBus()
    received = []
    bus.subscribe(TrafficBecameHigh, lambda event: received.append(("a", event)))
    bus.subscribe(TrafficBecameHigh, lambda event: received.append(("b", event)))
    bus.subscribe(str, lambda event: received.append(("other", event)))

    bus.publish(EVENT)

    assert received == [("a", EVENT), ("b", EVENT)]


def test_publish_without_subscribers_does_nothing():
    EventBus().publish(EVENT)


def test_subscriber_error_reaches_the_publisher():
    bus = EventBus()

    def fail(_):
        raise RuntimeError("boom")

    bus.subscribe(TrafficBecameHigh, fail)

    with pytest.raises(RuntimeError):
        bus.publish(EVENT)
