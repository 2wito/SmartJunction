"""The change stream, read over real HTTP."""

from contextlib import contextmanager
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest

CHANGED = "data: changed"


@contextmanager
def open_stream(api, timeout=5):
    with urlopen(f"{api.base_url}/events", timeout=timeout) as stream:
        assert stream.headers["content-type"].startswith("text/event-stream")
        # Every connection starts with a message, so a reconnect catches up.
        wait_for_change(stream)
        yield stream


def wait_for_change(stream) -> None:
    while (line := stream.readline().decode().strip()) != CHANGED:
        assert not line or line.startswith("retry:"), line


def set_traffic(api, level, intersection_id=1):
    path = f"/intersections/{intersection_id}/traffic"
    return api.request("PATCH", path, {"traffic_level": level})


def test_traffic_change_is_announced_after_it_is_saved(api):
    with open_stream(api) as stream:
        set_traffic(api, "HIGH")
        wait_for_change(stream)

        assert any(
            alert["kind"] == "HIGH_TRAFFIC"
            for alert in api.request("GET", "/alerts/active")
        )


def test_status_change_and_acknowledgement_are_announced(api):
    set_traffic(api, "HIGH")
    alert = api.request("GET", "/alerts/active")[0]

    with open_stream(api) as stream:
        api.request("POST", f"/alerts/{alert['id']}/acknowledge")
        wait_for_change(stream)
        api.request("PATCH", "/intersections/1/status", {"status": "OFFLINE"})
        wait_for_change(stream)


def test_every_open_page_is_told(api):
    with open_stream(api) as first, open_stream(api) as second:
        set_traffic(api, "MED")
        wait_for_change(first)
        wait_for_change(second)


def test_rejected_update_and_reads_are_not_announced(api):
    with open_stream(api, timeout=0.5) as stream:
        with pytest.raises(HTTPError):
            set_traffic(api, "HIGH", intersection_id=5)
        api.request("GET", "/intersections")

        with pytest.raises(TimeoutError):
            wait_for_change(stream)
