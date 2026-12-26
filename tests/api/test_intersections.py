from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from smart_junctions.main import create_app

ONLINE_ID = 1
OFFLINE_ID = 5


def find(client, intersection_id: int) -> dict:
    items = client.get("/intersections").json()
    return next(item for item in items if item["id"] == intersection_id)


def test_list_returns_demo_intersections(client):
    response = client.get("/intersections")

    assert response.status_code == 200
    items = response.json()
    assert [item["id"] for item in items] == [1, 2, 3, 4, 5]
    assert set(items[0]) == {"id", "name", "status", "traffic_level", "updated_at"}
    updated_at = datetime.fromisoformat(items[0]["updated_at"])
    assert updated_at.utcoffset() == timedelta(0)


@pytest.mark.parametrize("level", ["LOW", "MED", "HIGH"])
def test_update_traffic(client, level):
    response = client.patch(
        f"/intersections/{ONLINE_ID}/traffic", json={"traffic_level": level}
    )

    assert response.status_code == 200
    assert response.json()["traffic_level"] == level
    assert find(client, ONLINE_ID) == response.json()


def test_update_status_keeps_traffic_level(client):
    before = find(client, ONLINE_ID)

    response = client.patch(
        f"/intersections/{ONLINE_ID}/status", json={"status": "OFFLINE"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "OFFLINE"
    assert response.json()["traffic_level"] == before["traffic_level"]
    assert find(client, ONLINE_ID) == response.json()


def test_offline_intersection_rejects_traffic_until_back_online(client):
    url = f"/intersections/{OFFLINE_ID}"
    before = find(client, OFFLINE_ID)

    rejected = client.patch(f"{url}/traffic", json={"traffic_level": "HIGH"})

    assert rejected.status_code == 409
    assert find(client, OFFLINE_ID) == before

    client.patch(f"{url}/status", json={"status": "ONLINE"})
    accepted = client.patch(f"{url}/traffic", json={"traffic_level": "HIGH"})
    assert accepted.status_code == 200


@pytest.mark.parametrize(
    ("action", "body"),
    [("status", {"status": "ONLINE"}), ("traffic", {"traffic_level": "LOW"})],
)
def test_unknown_intersection_returns_404(client, action, body):
    response = client.patch(f"/intersections/999/{action}", json=body)

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("1/status", {"status": "BROKEN"}),
        ("1/traffic", {"traffic_level": "high"}),
        ("1/traffic", {"traffic_level": None}),
        ("1/traffic", {}),
        ("1/traffic", {"traffic_level": "LOW", "extra": 1}),
        ("abc/traffic", {"traffic_level": "LOW"}),
        ("0/traffic", {"traffic_level": "LOW"}),
        # Larger than SQLite's biggest integer.
        ("9223372036854775808/traffic", {"traffic_level": "LOW"}),
    ],
)
def test_invalid_request_returns_422(client, path, body):
    assert client.patch(f"/intersections/{path}", json=body).status_code == 422


def test_changes_survive_an_application_restart(db_path):
    with TestClient(create_app(db_path)) as client:
        client.patch("/intersections/1/traffic", json={"traffic_level": "MED"})

    with TestClient(create_app(db_path)) as client:
        assert find(client, 1)["traffic_level"] == "MED"


def test_parallel_requests_all_succeed(client):
    def update(number: int) -> int:
        level = ["LOW", "MED", "HIGH"][number % 3]
        return client.patch(
            f"/intersections/{number % 4 + 1}/traffic", json={"traffic_level": level}
        ).status_code

    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(update, range(40))) == {200}
