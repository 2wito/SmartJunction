import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from random import Random

import pytest

from smart_junctions.shared.database import connect


def report(client, level, intersection_id=1):
    client.patch(
        f"/intersections/{intersection_id}/traffic", json={"traffic_level": level}
    )


def set_status(client, status, intersection_id=1):
    client.patch(f"/intersections/{intersection_id}/status", json={"status": status})


def find(client, **params) -> list[dict]:
    response = client.get("/log", params=params)
    assert response.status_code == 200
    return response.json()["items"]


def insert(db_path, *times, intersection_id=1):
    with closing(connect(db_path)) as connection:
        connection.executemany(
            "INSERT INTO event_log (intersection_id, type, occurred_at)"
            " VALUES (?, 'WENT_OFFLINE', ?)",
            [(intersection_id, time) for time in times],
        )


def test_log_is_empty_at_first(client):
    assert client.get("/log").json() == {"items": [], "has_more": False}


def test_changes_are_logged_newest_first(client):
    report(client, "MED")
    report(client, "HIGH")
    set_status(client, "OFFLINE")
    set_status(client, "ONLINE")

    entries = find(client)

    assert [(e["type"], e["previous_level"], e["current_level"]) for e in entries] == [
        ("CAME_ONLINE", None, None),
        ("WENT_OFFLINE", None, None),
        ("TRAFFIC_CHANGED", "MED", "HIGH"),
        ("TRAFFIC_CHANGED", "LOW", "MED"),
    ]


def test_reports_that_change_nothing_or_are_rejected_are_not_logged(client):
    report(client, "LOW")
    set_status(client, "ONLINE")
    report(client, "HIGH", intersection_id=5)

    assert find(client) == []


def test_filter_by_intersection(client):
    report(client, "HIGH", intersection_id=1)
    report(client, "HIGH", intersection_id=2)

    assert [e["intersection_id"] for e in find(client, intersection_id=2)] == [2]
    assert find(client, intersection_id=999) == []


def test_time_range_includes_start_and_excludes_end(client, db_path):
    insert(
        db_path,
        "2026-01-01T09:59:59.999999+00:00",
        "2026-01-01T10:00:00+00:00",
        "2026-01-01T10:59:59.500000+00:00",
        "2026-01-01T11:00:00+00:00",
    )

    entries = find(client, start="2026-01-01T10:00:00Z", end="2026-01-01T11:00:00Z")

    assert [e["occurred_at"] for e in entries] == [
        "2026-01-01T10:59:59.500000Z",
        "2026-01-01T10:00:00Z",
    ]


def test_time_range_understands_other_time_zones(client, db_path):
    insert(db_path, "2026-01-01T10:30:00+00:00")

    inside = {"start": "2026-01-01T12:00:00+02:00", "end": "2026-01-01T13:00:00+02:00"}
    outside = {"start": "2026-01-01T10:00:00+02:00", "end": "2026-01-01T11:00:00+02:00"}

    assert len(find(client, **inside)) == 1
    assert find(client, **outside) == []


def test_filters_are_combined(client, db_path):
    insert(db_path, "2026-01-01T10:00:00+00:00", "2026-01-02T10:00:00+00:00")
    insert(db_path, "2026-01-02T10:00:00+00:00", intersection_id=2)

    [entry] = find(client, intersection_id=1, start="2026-01-02T00:00:00Z")

    assert entry["intersection_id"] == 1
    assert entry["occurred_at"] == "2026-01-02T10:00:00Z"


def test_limit_and_has_more(client, db_path):
    start = datetime.fromisoformat("2026-01-01T00:00:00+00:00")
    insert(db_path, *[(start + timedelta(minutes=i)).isoformat() for i in range(60)])

    assert len(client.get("/log").json()["items"]) == 50
    assert client.get("/log").json()["has_more"] is True
    assert client.get("/log", params={"limit": 60}).json()["has_more"] is False


@pytest.mark.parametrize(
    "params",
    [
        {"intersection_id": "abc"},
        {"intersection_id": 0},
        {"intersection_id": 2**63},
        {"limit": 0},
        {"limit": 501},
        {"start": "yesterday"},
        {"start": "2026-01-01T10:00:00"},
        {"start": "0001-01-01T00:00:00+14:00"},
        {"end": "9999-12-31T23:59:59-14:00"},
        {"start": "' OR 1=1 --"},
    ],
)
def test_invalid_filter_returns_422(client, params):
    assert client.get("/log", params=params).status_code == 422


def test_reversed_range_is_empty(client):
    report(client, "HIGH")

    range = {"start": "2030-01-01T00:00:00Z", "end": "2020-01-01T00:00:00Z"}
    assert find(client, **range) == []


def test_failed_log_entry_cancels_the_whole_update(client, db_path):
    before = client.get("/intersections").json()
    alerts = client.get("/alerts/active").json()
    with closing(connect(db_path)) as connection:
        connection.execute("DROP TABLE event_log")

    with pytest.raises(sqlite3.OperationalError):
        report(client, "HIGH")

    assert client.get("/intersections").json() == before
    assert client.get("/alerts/active").json() == alerts


def test_log_explains_the_current_state(client):
    """Replaying the log from the start gives the current state."""
    state = {
        i["id"]: [i["status"], i["traffic_level"]]
        for i in client.get("/intersections").json()
    }
    random = Random(1)
    for _ in range(200):
        id = random.randint(1, 5)
        if random.random() < 0.3:
            set_status(client, random.choice(["ONLINE", "OFFLINE"]), id)
        else:
            report(client, random.choice(["LOW", "MED", "HIGH"]), id)

    for entry in reversed(find(client, limit=500)):
        current = state[entry["intersection_id"]]
        if entry["type"] == "TRAFFIC_CHANGED":
            assert current == ["ONLINE", entry["previous_level"]]
            current[1] = entry["current_level"]
        else:
            status = "OFFLINE" if entry["type"] == "WENT_OFFLINE" else "ONLINE"
            assert current[0] != status
            current[0] = status

    assert state == {
        i["id"]: [i["status"], i["traffic_level"]]
        for i in client.get("/intersections").json()
    }
