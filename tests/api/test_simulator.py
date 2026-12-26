"""The simulator against a real server, over real HTTP."""

import time
from random import Random
from threading import Thread

import pytest
import uvicorn

from smart_junctions.main import create_app
from smart_junctions.simulator import __main__ as simulator
from smart_junctions.simulator.__main__ import ApiClient, main, report_once


@pytest.fixture
def api(db_path):
    config = uvicorn.Config(create_app(db_path), port=0, log_level="warning")
    server = uvicorn.Server(config)
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert thread.is_alive() and time.monotonic() < deadline, "server did not start"
        time.sleep(0.01)
    port = server.servers[0].sockets[0].getsockname()[1]
    yield ApiClient(f"http://127.0.0.1:{port}")
    server.should_exit = True
    thread.join(timeout=10)


def by_id(api) -> dict[int, dict]:
    return {item["id"]: item for item in api.request("GET", "/intersections")}


def test_reports_online_intersections_and_skips_offline_ones(api):
    before = by_id(api)

    report_once(api, Random(1))

    after = by_id(api)
    assert after[5] == before[5]
    assert all(after[id]["updated_at"] > before[id]["updated_at"] for id in (1, 2, 3, 4))


def test_returned_changes_match_the_server(api):
    before = by_id(api)

    changes = report_once(api, Random(1))

    after = by_id(api)
    assert changes == [
        (id, before[id]["traffic_level"], after[id]["traffic_level"])
        for id in before
        if before[id]["traffic_level"] != after[id]["traffic_level"]
    ]


def test_running_for_a_while_creates_alerts(api):
    random = Random(1)
    for _ in range(30):
        report_once(api, random)

    assert api.request("GET", "/alerts/active")


def test_intersection_that_goes_offline_mid_round_is_skipped(api):
    class DisconnectsAfterListing(ApiClient):
        def request(self, method, path, body=None):
            result = super().request(method, path, body)
            if method == "GET":
                super().request("PATCH", "/intersections/1/status", {"status": "OFFLINE"})
            return result

    report_once(DisconnectsAfterListing(api.base_url), Random(1))

    items = by_id(api)
    assert items[1]["status"] == "OFFLINE"
    assert items[4]["updated_at"] > items[1]["updated_at"]


def test_keeps_trying_when_the_server_is_down_and_stops_on_ctrl_c(monkeypatch, capsys):
    pauses = []

    def pause(seconds):
        pauses.append(seconds)
        if len(pauses) == 2:
            raise KeyboardInterrupt

    monkeypatch.setattr(simulator, "sleep", pause)

    # Nothing can listen on port 0, so every connection fails.
    main(["--url", "http://127.0.0.1:0", "--interval", "2"])

    assert pauses == [2, 2]
    assert capsys.readouterr().out.count("Cannot report") == 2


@pytest.mark.parametrize("interval", ["0", "-1", "nan", "inf", "abc"])
def test_invalid_interval_is_rejected(interval):
    with pytest.raises(SystemExit):
        main(["--interval", interval])
