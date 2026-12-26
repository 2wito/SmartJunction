import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta, timezone
from threading import Barrier

import pytest

from smart_junctions.intersections.adapters.seed import seed_if_empty
from smart_junctions.intersections.adapters.sqlite import (
    SqliteIntersectionRepository,
    create_schema,
)
from smart_junctions.intersections.domain.intersection import (
    Intersection,
    IntersectionStatus,
    TrafficLevel,
)
from smart_junctions.shared.database import connect, transaction

NOW = datetime(2026, 1, 1, 12, 0, 0, 123456, tzinfo=UTC)


def make_intersection(id: int = 1, **changes) -> Intersection:
    values = {
        "name": "צומת הרצל",
        "status": IntersectionStatus.ONLINE,
        "traffic_level": TrafficLevel.LOW,
        "updated_at": NOW,
    }
    return Intersection(id=id, **(values | changes))


@pytest.fixture
def repository(connection):
    return SqliteIntersectionRepository(connection)


def test_saved_intersection_survives_reopening_the_database(repository, db_path):
    repository.save(make_intersection())

    reopened = connect(db_path)
    try:
        loaded = SqliteIntersectionRepository(reopened).get(1)
    finally:
        reopened.close()

    assert loaded == make_intersection()
    assert isinstance(loaded.status, IntersectionStatus)
    assert isinstance(loaded.traffic_level, TrafficLevel)


def test_save_updates_an_existing_intersection(repository):
    repository.save(make_intersection())
    changed = make_intersection(
        status=IntersectionStatus.OFFLINE,
        traffic_level=TrafficLevel.HIGH,
        updated_at=NOW + timedelta(minutes=1),
    )

    repository.save(changed)

    assert repository.list_all() == [changed]


def test_get_unknown_id_returns_none(repository):
    assert repository.get(999) is None


def test_list_all_is_empty_at_first_then_ordered_by_id(repository):
    assert repository.list_all() == []

    for id in (3, 1, 2):
        repository.save(make_intersection(id))

    assert [item.id for item in repository.list_all()] == [1, 2, 3]


def test_time_with_another_offset_is_stored_as_the_same_utc_moment(repository):
    local = NOW.astimezone(timezone(timedelta(hours=2)))

    repository.save(make_intersection(updated_at=local))

    loaded = repository.get(1)
    assert loaded.updated_at == NOW
    assert loaded.updated_at.utcoffset() == timedelta(0)


def test_time_without_timezone_is_rejected(repository):
    with pytest.raises(ValueError):
        repository.save(make_intersection(updated_at=datetime(2026, 1, 1)))


@pytest.mark.parametrize(
    "changes", [{"name": "  "}, {"status": "BROKEN"}, {"traffic_level": "EXTREME"}]
)
def test_database_rejects_invalid_values(repository, changes):
    with pytest.raises(sqlite3.IntegrityError):
        repository.save(make_intersection(**changes))


def test_create_schema_twice_keeps_data(connection, repository):
    repository.save(make_intersection())

    create_schema(connection)

    assert len(repository.list_all()) == 1


def test_simultaneous_high_reports_produce_one_event(repository, db_path):
    repository.save(make_intersection())
    barrier = Barrier(2)

    def report_high(_):
        connection = connect(db_path)
        try:
            repo = SqliteIntersectionRepository(connection)
            barrier.wait(timeout=5)
            with transaction(connection):
                intersection = repo.get(1)
                event = intersection.report_traffic(TrafficLevel.HIGH, at=NOW)
                repo.save(intersection)
            return event
        finally:
            connection.close()

    with ThreadPoolExecutor(2) as pool:
        events = list(pool.map(report_high, range(2)))

    assert sum(event is not None for event in events) == 1


def test_seed_adds_demo_data_without_high_traffic(repository):
    seed_if_empty(repository, at=NOW)

    seeded = repository.list_all()
    assert seeded
    # A seeded HIGH would have no matching alert.
    assert all(item.traffic_level is not TrafficLevel.HIGH for item in seeded)


def test_seed_does_not_overwrite_existing_data(repository):
    existing = make_intersection(traffic_level=TrafficLevel.HIGH)
    repository.save(existing)

    seed_if_empty(repository, at=NOW)

    assert repository.list_all() == [existing]
