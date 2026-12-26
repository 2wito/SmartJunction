from datetime import UTC, datetime, timedelta

import pytest

from smart_junctions.intersections.domain.intersection import (
    Intersection,
    IntersectionOfflineError,
    IntersectionStatus,
    TrafficLevel,
)
from smart_junctions.shared.events import (
    IntersectionCameOnline,
    IntersectionWentOffline,
    TrafficBecameHigh,
    TrafficLeftHigh,
)

CREATED = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
LATER = CREATED + timedelta(minutes=5)


def make_intersection(
    status: IntersectionStatus = IntersectionStatus.ONLINE,
    traffic_level: TrafficLevel = TrafficLevel.LOW,
) -> Intersection:
    return Intersection(
        id=1,
        name="Main St",
        status=status,
        traffic_level=traffic_level,
        updated_at=CREATED,
    )


@pytest.mark.parametrize("previous", [TrafficLevel.LOW, TrafficLevel.MED])
def test_moving_to_high_returns_event(previous):
    intersection = make_intersection(traffic_level=previous)

    event = intersection.report_traffic(TrafficLevel.HIGH, at=LATER)

    assert event == TrafficBecameHigh(intersection_id=1, occurred_at=LATER)
    assert intersection.traffic_level is TrafficLevel.HIGH
    assert intersection.updated_at == LATER


def test_repeated_high_returns_no_event_but_refreshes_updated_at():
    intersection = make_intersection(traffic_level=TrafficLevel.HIGH)

    assert intersection.report_traffic(TrafficLevel.HIGH, at=LATER) is None
    assert intersection.updated_at == LATER


@pytest.mark.parametrize("level", [TrafficLevel.LOW, TrafficLevel.MED])
def test_leaving_high_returns_event(level):
    intersection = make_intersection(traffic_level=TrafficLevel.HIGH)

    event = intersection.report_traffic(level, at=LATER)

    assert event == TrafficLeftHigh(intersection_id=1, occurred_at=LATER)
    assert intersection.traffic_level is level


def test_moving_between_low_and_med_returns_no_event():
    intersection = make_intersection()

    assert intersection.report_traffic(TrafficLevel.MED, at=LATER) is None
    assert intersection.report_traffic(TrafficLevel.LOW, at=LATER) is None


def test_returning_to_high_after_a_drop_returns_event_again():
    intersection = make_intersection(traffic_level=TrafficLevel.HIGH)
    intersection.report_traffic(TrafficLevel.MED, at=CREATED)

    assert intersection.report_traffic(
        TrafficLevel.HIGH, at=LATER
    ) == TrafficBecameHigh(intersection_id=1, occurred_at=LATER)


def test_offline_intersection_rejects_traffic_and_stays_unchanged():
    intersection = make_intersection(
        status=IntersectionStatus.OFFLINE, traffic_level=TrafficLevel.MED
    )

    with pytest.raises(IntersectionOfflineError):
        intersection.report_traffic(TrafficLevel.HIGH, at=LATER)

    assert intersection.traffic_level is TrafficLevel.MED
    assert intersection.updated_at == CREATED


def test_going_offline_keeps_last_known_traffic():
    intersection = make_intersection(traffic_level=TrafficLevel.HIGH)

    event = intersection.change_status(IntersectionStatus.OFFLINE, at=LATER)

    assert event == IntersectionWentOffline(intersection_id=1, occurred_at=LATER)
    assert intersection.status is IntersectionStatus.OFFLINE
    assert intersection.traffic_level is TrafficLevel.HIGH
    assert intersection.updated_at == LATER


def test_intersection_accepts_traffic_after_coming_back_online():
    intersection = make_intersection(status=IntersectionStatus.OFFLINE)
    event = intersection.change_status(IntersectionStatus.ONLINE, at=LATER)
    assert event == IntersectionCameOnline(intersection_id=1, occurred_at=LATER)

    intersection.report_traffic(TrafficLevel.MED, at=LATER)

    assert intersection.traffic_level is TrafficLevel.MED


@pytest.mark.parametrize("status", list(IntersectionStatus))
def test_unchanged_status_returns_no_event(status):
    intersection = make_intersection(status=status)

    assert intersection.change_status(status, at=LATER) is None
