from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from smart_junctions.main import create_app


def report(client, level: str, intersection_id: int = 1) -> None:
    response = client.patch(
        f"/intersections/{intersection_id}/traffic", json={"traffic_level": level}
    )
    assert response.status_code == 200


def set_status(client, status: str, intersection_id: int = 1) -> None:
    response = client.patch(
        f"/intersections/{intersection_id}/status", json={"status": status}
    )
    assert response.status_code == 200


def active(client, kind: str = "HIGH_TRAFFIC") -> list[dict]:
    response = client.get("/alerts/active")
    assert response.status_code == 200
    return [alert for alert in response.json() if alert["kind"] == kind]


def test_no_traffic_alerts_at_first(client):
    assert active(client) == []


def test_high_traffic_appears_in_active_alerts(client):
    report(client, "HIGH")

    [alert] = active(client)
    assert set(alert) == {
        "id",
        "intersection_id",
        "kind",
        "status",
        "created_at",
        "acknowledged_at",
        "ongoing",
    }
    assert alert["intersection_id"] == 1
    assert alert["status"] == "ACTIVE"
    assert alert["acknowledged_at"] is None
    assert datetime.fromisoformat(alert["created_at"]).utcoffset() == timedelta(0)


def test_active_alerts_are_newest_first(client):
    report(client, "HIGH", intersection_id=2)
    report(client, "HIGH", intersection_id=1)

    assert [alert["intersection_id"] for alert in active(client)] == [1, 2]


def test_acknowledged_alert_stays_listed_last_while_traffic_is_high(client):
    report(client, "HIGH", intersection_id=1)
    report(client, "HIGH", intersection_id=2)
    newest, oldest = active(client)

    response = client.post(f"/alerts/{newest['id']}/acknowledge")

    assert response.status_code == 200
    assert response.json()["status"] == "ACKNOWLEDGED"
    assert response.json()["acknowledged_at"] is not None
    assert active(client) == [oldest, response.json()]


@pytest.mark.parametrize("level", ["LOW", "MED"])
def test_acknowledged_alert_leaves_the_list_when_traffic_drops(client, level):
    report(client, "HIGH")
    client.post(f"/alerts/{active(client)[0]['id']}/acknowledge")

    report(client, level)

    assert active(client) == []


def test_acknowledging_after_traffic_dropped_removes_the_alert(client):
    report(client, "HIGH")
    report(client, "LOW")
    [alert] = active(client)

    client.post(f"/alerts/{alert['id']}/acknowledge")

    assert active(client) == []


def test_unacknowledged_alert_reused_by_a_second_rise_stays_after_acknowledgement(
    client,
):
    for level in ("HIGH", "LOW", "HIGH"):
        report(client, level)
    [alert] = active(client)

    client.post(f"/alerts/{alert['id']}/acknowledge")

    assert [item["id"] for item in active(client)] == [alert["id"]]


def test_acknowledging_twice_returns_the_same_result(client):
    report(client, "HIGH")
    url = f"/alerts/{active(client)[0]['id']}/acknowledge"

    first = client.post(url)
    second = client.post(url)

    assert second.status_code == 200
    assert second.json() == first.json()


def test_parallel_acknowledgements_all_return_the_same_result(client):
    report(client, "HIGH")
    url = f"/alerts/{active(client)[0]['id']}/acknowledge"

    with ThreadPoolExecutor(8) as pool:
        responses = list(pool.map(lambda _: client.post(url), range(16)))

    assert {response.status_code for response in responses} == {200}
    assert len({response.json()["acknowledged_at"] for response in responses}) == 1


def test_acknowledge_does_not_change_the_intersection(client):
    report(client, "HIGH")
    before = client.get("/intersections").json()

    client.post(f"/alerts/{active(client)[0]['id']}/acknowledge")

    assert client.get("/intersections").json() == before


def test_new_alert_after_acknowledgement_needs_a_new_rise(client):
    report(client, "HIGH")
    first_id = active(client)[0]["id"]
    client.post(f"/alerts/{first_id}/acknowledge")

    report(client, "HIGH")
    assert [alert["id"] for alert in active(client)] == [first_id]

    report(client, "LOW")
    report(client, "HIGH")
    [second] = active(client)
    assert second["id"] != first_id


def test_alert_of_an_offline_intersection_can_be_acknowledged(client):
    report(client, "HIGH")
    client.patch("/intersections/1/status", json={"status": "OFFLINE"})
    [alert] = active(client)

    assert client.post(f"/alerts/{alert['id']}/acknowledge").status_code == 200
    # The last known traffic is still HIGH.
    assert [item["status"] for item in active(client)] == ["ACKNOWLEDGED"]


def test_unknown_alert_returns_404(client):
    assert client.post("/alerts/999/acknowledge").status_code == 404


@pytest.mark.parametrize("alert_id", ["abc", "0", "-1", "9223372036854775808"])
def test_invalid_alert_id_returns_422(client, alert_id):
    assert client.post(f"/alerts/{alert_id}/acknowledge").status_code == 422


def test_acknowledgement_survives_an_application_restart(db_path):
    with TestClient(create_app(db_path)) as client:
        report(client, "HIGH")
        client.post(f"/alerts/{active(client)[0]['id']}/acknowledge")

    with TestClient(create_app(db_path)) as client:
        assert [alert["status"] for alert in active(client)] == ["ACKNOWLEDGED"]


def test_demo_intersection_that_starts_offline_has_an_alert(client):
    [alert] = active(client, "OFFLINE")

    assert alert["intersection_id"] == 5
    assert alert["ongoing"] is True


def test_disconnecting_creates_one_alert(client):
    set_status(client, "OFFLINE")
    set_status(client, "OFFLINE")

    assert [item["intersection_id"] for item in active(client, "OFFLINE")] == [1, 5]


def test_offline_alert_leaves_only_when_acknowledged_and_back_online(client):
    [alert] = active(client, "OFFLINE")
    client.post(f"/alerts/{alert['id']}/acknowledge")
    [still_listed] = active(client, "OFFLINE")
    assert still_listed["status"] == "ACKNOWLEDGED"

    set_status(client, "ONLINE", intersection_id=5)

    assert active(client, "OFFLINE") == []


def test_unacknowledged_offline_alert_waits_after_reconnecting(client):
    set_status(client, "ONLINE", intersection_id=5)

    [alert] = active(client, "OFFLINE")
    assert (alert["status"], alert["ongoing"]) == ("ACTIVE", False)

    client.post(f"/alerts/{alert['id']}/acknowledge")
    assert active(client, "OFFLINE") == []


def test_high_intersection_that_disconnects_has_both_alerts(client):
    report(client, "HIGH")
    set_status(client, "OFFLINE")

    kinds = {a["kind"] for a in client.get("/alerts/active").json()}
    assert kinds == {"HIGH_TRAFFIC", "OFFLINE"}
    [traffic] = active(client)
    client.post(f"/alerts/{traffic['id']}/acknowledge")
    assert active(client, "OFFLINE")[0]["status"] == "ACTIVE"


def test_restart_does_not_reopen_an_acknowledged_offline_alert(db_path):
    with TestClient(create_app(db_path)) as client:
        client.post(f"/alerts/{active(client, 'OFFLINE')[0]['id']}/acknowledge")
        before = client.get("/alerts/active").json()

    with TestClient(create_app(db_path)) as client:
        assert client.get("/alerts/active").json() == before
