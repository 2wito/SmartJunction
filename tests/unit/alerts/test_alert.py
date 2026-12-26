from datetime import UTC, datetime, timedelta

from smart_junctions.alerts.domain.alert import Alert, AlertKind, AlertStatus

CREATED = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
FIRST = CREATED + timedelta(minutes=1)
SECOND = CREATED + timedelta(minutes=2)


def make_alert() -> Alert:
    return Alert(
        id=1,
        intersection_id=1,
        kind=AlertKind.HIGH_TRAFFIC,
        status=AlertStatus.ACTIVE,
        created_at=CREATED,
        acknowledged_at=None,
        ongoing=True,
    )


def test_acknowledge_records_status_and_time():
    alert = make_alert()

    alert.acknowledge(at=FIRST)

    assert alert.status is AlertStatus.ACKNOWLEDGED
    assert alert.acknowledged_at == FIRST
    assert alert.created_at == CREATED


def test_second_acknowledge_keeps_the_first_time():
    alert = make_alert()
    alert.acknowledge(at=FIRST)

    alert.acknowledge(at=SECOND)

    assert alert.acknowledged_at == FIRST
