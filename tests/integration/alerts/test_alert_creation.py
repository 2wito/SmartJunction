"""Traffic reports create alerts through the real application wiring."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager

import pytest

from smart_junctions.alerts.adapters.sqlite import SqliteAlertRepository
from smart_junctions.bootstrap import Container
from smart_junctions.intersections.domain.intersection import (
    IntersectionOfflineError,
    TrafficLevel,
)
from smart_junctions.shared.database import connect

LOW, MED, HIGH = TrafficLevel.LOW, TrafficLevel.MED, TrafficLevel.HIGH
OFFLINE_ID = 5


@pytest.fixture
def container(db_path):
    container = Container(db_path)
    container.initialize_database()
    return container


def report(container, level, intersection_id=1):
    with contextmanager(container.intersection_service)() as service:
        return service.report_traffic(intersection_id, level)


def active_alerts(db_path):
    with closing(connect(db_path)) as connection:
        return SqliteAlertRepository(connection).list_active()


def execute(db_path, sql):
    with closing(connect(db_path)) as connection:
        return connection.execute(sql).fetchall()


def test_moving_to_high_creates_an_alert_with_the_report_time(container, db_path):
    intersection = report(container, HIGH)

    [alert] = active_alerts(db_path)
    assert alert.intersection_id == 1
    assert alert.created_at == intersection.updated_at


@pytest.mark.parametrize("levels", [[LOW], [MED], [MED, LOW]])
def test_lower_levels_create_no_alert(container, db_path, levels):
    for level in levels:
        report(container, level)

    assert active_alerts(db_path) == []


@pytest.mark.parametrize("levels", [[HIGH, HIGH], [HIGH, MED, HIGH]])
def test_no_second_alert_while_one_is_active(container, db_path, levels):
    for level in levels:
        report(container, level)

    assert len(active_alerts(db_path)) == 1


def test_alert_stays_active_after_traffic_drops(container, db_path):
    report(container, HIGH)
    report(container, LOW)

    assert len(active_alerts(db_path)) == 1


def test_after_acknowledgement_only_a_new_rise_creates_an_alert(container, db_path):
    report(container, HIGH)
    execute(
        db_path,
        "UPDATE alerts SET status = 'ACKNOWLEDGED', acknowledged_at = created_at",
    )

    report(container, HIGH)
    assert execute(db_path, "SELECT count(*) FROM alerts")[0][0] == 1

    report(container, MED)
    report(container, HIGH)
    assert len(active_alerts(db_path)) == 1
    assert execute(db_path, "SELECT count(*) FROM alerts")[0][0] == 2


def test_each_intersection_gets_its_own_alert(container, db_path):
    report(container, HIGH, intersection_id=1)
    report(container, HIGH, intersection_id=2)

    assert {alert.intersection_id for alert in active_alerts(db_path)} == {1, 2}


def test_rejected_offline_report_creates_no_alert(container, db_path):
    with pytest.raises(IntersectionOfflineError):
        report(container, HIGH, intersection_id=OFFLINE_ID)

    assert active_alerts(db_path) == []


def test_failed_alert_also_cancels_the_traffic_update(container, db_path):
    execute(db_path, "DROP TABLE alerts")

    with pytest.raises(sqlite3.OperationalError):
        report(container, HIGH)

    [row] = execute(db_path, "SELECT traffic_level FROM intersections WHERE id = 1")
    assert row["traffic_level"] == "LOW"


def test_simultaneous_high_reports_create_one_alert(container, db_path):
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: report(container, HIGH), range(16)))

    assert len(active_alerts(db_path)) == 1


def test_database_from_before_alerts_existed_is_upgraded(container, db_path):
    report(container, MED)
    execute(db_path, "DROP TABLE alerts")

    container.initialize_database()
    intersection = report(container, HIGH)

    assert intersection.traffic_level is HIGH
    assert len(active_alerts(db_path)) == 1


def test_upgrade_marks_only_the_latest_alert_of_high_intersections(container, db_path):
    acknowledge = "UPDATE alerts SET status = 'ACKNOWLEDGED', acknowledged_at = created_at"
    for level in (HIGH, LOW):
        report(container, level)
        execute(db_path, acknowledge)
    report(container, HIGH)
    report(container, HIGH, intersection_id=2)
    report(container, LOW, intersection_id=2)
    execute(db_path, acknowledge)
    execute(db_path, "ALTER TABLE alerts DROP COLUMN traffic_high")

    container.initialize_database()
    container.initialize_database()

    assert [alert.id for alert in active_alerts(db_path)] == [2]
