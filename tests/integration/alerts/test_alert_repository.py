import sqlite3
from datetime import UTC, datetime, timedelta

import pytest

from smart_junctions.alerts.adapters.sqlite import (
    SqliteAlertRepository,
    create_schema,
)
from smart_junctions.alerts.domain.alert import Alert, AlertKind, AlertStatus

HIGH_TRAFFIC = AlertKind.HIGH_TRAFFIC
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.fixture
def repository(connection):
    create_schema(connection)
    return SqliteAlertRepository(connection)


def test_added_alert_is_active_and_can_be_read_back(repository):
    alert = repository.add_active(1, HIGH_TRAFFIC, created_at=NOW)

    assert alert == Alert(
        id=alert.id,
        intersection_id=1,
        kind=HIGH_TRAFFIC,
        status=AlertStatus.ACTIVE,
        created_at=NOW,
        acknowledged_at=None,
        ongoing=True,
    )
    assert repository.list_active() == [alert]
    assert repository.latest_for(1, HIGH_TRAFFIC) == alert
    assert repository.latest_for(2, HIGH_TRAFFIC) is None
    assert repository.latest_for(1, AlertKind.OFFLINE) is None


def test_active_alerts_are_listed_newest_first(repository):
    older = repository.add_active(1, HIGH_TRAFFIC, NOW)
    newer = repository.add_active(2, HIGH_TRAFFIC, NOW + timedelta(minutes=1))

    assert repository.list_active() == [newer, older]


def test_database_rejects_a_second_active_alert_for_an_intersection(repository):
    repository.add_active(1, HIGH_TRAFFIC, NOW)

    with pytest.raises(sqlite3.IntegrityError):
        repository.add_active(1, HIGH_TRAFFIC, NOW)


def test_database_rejects_acknowledged_status_without_a_time(repository, connection):
    repository.add_active(1, HIGH_TRAFFIC, NOW)

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("UPDATE alerts SET status = 'ACKNOWLEDGED'")


def test_time_without_timezone_is_rejected(repository):
    with pytest.raises(ValueError):
        repository.add_active(1, HIGH_TRAFFIC, datetime(2026, 1, 1))


def test_an_intersection_can_have_one_active_alert_of_each_kind(repository):
    repository.add_active(1, HIGH_TRAFFIC, NOW)
    repository.add_active(1, AlertKind.OFFLINE, NOW)

    assert len(repository.list_active()) == 2
