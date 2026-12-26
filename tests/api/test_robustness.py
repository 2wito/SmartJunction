from collections import Counter
from contextlib import closing
from random import Random

import pytest

from smart_junctions.shared import database
from smart_junctions.shared.database import connect, transaction


@pytest.mark.parametrize("seed", range(5))
def test_alerts_always_match_the_intersections(client, seed):
    """After any sequence of actions, each current problem is listed once."""
    random = Random(seed)
    for _ in range(80):
        id = random.randint(1, 5)
        action = random.choice(["status", "traffic", "traffic", "acknowledge"])
        if action == "status":
            body = {"status": random.choice(["ONLINE", "OFFLINE"])}
            client.patch(f"/intersections/{id}/status", json=body)
        elif action == "traffic":
            body = {"traffic_level": random.choice(["LOW", "MED", "HIGH"])}
            client.patch(f"/intersections/{id}/traffic", json=body)
        elif alerts := client.get("/alerts/active").json():
            client.post(f"/alerts/{random.choice(alerts)['id']}/acknowledge")

        alerts = client.get("/alerts/active").json()
        problems = set()
        for item in client.get("/intersections").json():
            if item["traffic_level"] == "HIGH":
                problems.add((item["id"], "HIGH_TRAFFIC"))
            if item["status"] == "OFFLINE":
                problems.add((item["id"], "OFFLINE"))
        listed = Counter((a["intersection_id"], a["kind"]) for a in alerts)
        ongoing = {(a["intersection_id"], a["kind"]) for a in alerts if a["ongoing"]}
        assert ongoing == problems
        assert all(count == 1 for count in listed.values())
        assert all(a["ongoing"] or a["status"] == "ACTIVE" for a in alerts)


def test_locked_database_returns_503_and_then_recovers(client, db_path, monkeypatch):
    monkeypatch.setattr(database, "BUSY_TIMEOUT_SECONDS", 0.05)
    url, body = "/intersections/1/traffic", {"traffic_level": "MED"}

    with closing(connect(db_path)) as other, transaction(other):
        assert client.patch(url, json=body).status_code == 503

    assert client.patch(url, json=body).status_code == 200


@pytest.mark.parametrize(
    ("content", "status"),
    [(b"", 422), (b"{", 422), (b"[]", 422), (b"null", 422), (b"\xff", 400)],
)
def test_malformed_body_is_a_client_error(client, content, status):
    response = client.patch(
        "/intersections/1/traffic",
        content=content,
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == status
