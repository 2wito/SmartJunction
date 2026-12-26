"""Connects the ports to their adapters."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

from smart_junctions.alerts.adapters import sqlite as alerts_sqlite
from smart_junctions.alerts.application.service import AlertService
from smart_junctions.intersections.adapters import sqlite as intersections_sqlite
from smart_junctions.intersections.adapters.seed import seed_if_empty
from smart_junctions.intersections.application.service import IntersectionService
from smart_junctions.intersections.domain.intersection import TrafficLevel
from smart_junctions.shared.change_notifier import ChangeNotifier
from smart_junctions.shared.database import connect, transaction
from smart_junctions.shared.event_bus import EventBus
from smart_junctions.shared.events import TrafficBecameHigh, TrafficLeftHigh


def utc_now() -> datetime:
    return datetime.now(UTC)


class Container:
    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self.changes = ChangeNotifier()

    @contextmanager
    def _announced_transaction(self, connection: sqlite3.Connection) -> Iterator[None]:
        """Announce a change only after it was committed."""
        with transaction(connection):
            yield
        self.changes.notify()

    def _alert_service(self, connection: sqlite3.Connection) -> AlertService:
        return AlertService(
            repository=alerts_sqlite.SqliteAlertRepository(connection),
            transaction=lambda: self._announced_transaction(connection),
            clock=utc_now,
        )

    def initialize_database(self) -> None:
        with closing(connect(self._db_path)) as connection, transaction(connection):
            intersections_sqlite.create_schema(connection)
            alerts_sqlite.create_schema(connection)
            repository = intersections_sqlite.SqliteIntersectionRepository(connection)
            seed_if_empty(repository, at=utc_now())
            alerts_sqlite.upgrade_schema(
                connection,
                high_intersection_ids=[
                    intersection.id
                    for intersection in repository.list_all()
                    if intersection.traffic_level is TrafficLevel.HIGH
                ],
            )

    def intersection_service(self) -> Iterator[IntersectionService]:
        """Yield a service with its own connection, closed after the request."""
        with closing(connect(self._db_path)) as connection:
            # Alerts share this connection, so both modules commit together.
            alerts = self._alert_service(connection)
            bus = EventBus()
            bus.subscribe(TrafficBecameHigh, alerts.on_traffic_became_high)
            bus.subscribe(TrafficLeftHigh, alerts.on_traffic_left_high)
            yield IntersectionService(
                repository=intersections_sqlite.SqliteIntersectionRepository(connection),
                transaction=lambda: self._announced_transaction(connection),
                clock=utc_now,
                publish=bus.publish,
            )

    def alert_service(self) -> Iterator[AlertService]:
        """Yield a service with its own connection, closed after the request."""
        with closing(connect(self._db_path)) as connection:
            yield self._alert_service(connection)
