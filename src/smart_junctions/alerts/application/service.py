from datetime import datetime

from smart_junctions.alerts.application.ports import AlertRepository
from smart_junctions.alerts.domain.alert import Alert, AlertKind, AlertStatus
from smart_junctions.shared.events import (
    IntersectionCameOnline,
    IntersectionWentOffline,
    TrafficBecameHigh,
    TrafficLeftHigh,
)
from smart_junctions.shared.ports import Clock, TransactionFactory


class AlertNotFoundError(Exception):
    def __init__(self, alert_id: int) -> None:
        super().__init__(f"Alert {alert_id} was not found")
        self.alert_id = alert_id


class AlertService:
    def __init__(
        self,
        repository: AlertRepository,
        transaction: TransactionFactory,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._transaction = transaction
        self._clock = clock

    def list_active(self) -> list[Alert]:
        return self._repository.list_active()

    def acknowledge(self, alert_id: int) -> Alert:
        with self._transaction():
            alert = self._repository.get(alert_id)
            if alert is None:
                raise AlertNotFoundError(alert_id)
            alert.acknowledge(at=self._clock())
            self._repository.update(alert)
        return alert

    # The methods below run inside the caller's transaction.

    def on_traffic_became_high(self, event: TrafficBecameHigh) -> None:
        self._start(event.intersection_id, AlertKind.HIGH_TRAFFIC, event.occurred_at)

    def on_traffic_left_high(self, event: TrafficLeftHigh) -> None:
        self._end(event.intersection_id, AlertKind.HIGH_TRAFFIC)

    def on_intersection_went_offline(self, event: IntersectionWentOffline) -> None:
        self._start(event.intersection_id, AlertKind.OFFLINE, event.occurred_at)

    def on_intersection_came_online(self, event: IntersectionCameOnline) -> None:
        self._end(event.intersection_id, AlertKind.OFFLINE)

    def ensure_ongoing(
        self, intersection_id: int, kind: AlertKind, since: datetime
    ) -> None:
        """Make sure a problem that exists at startup is listed.

        Covers demo data and databases from older versions. An alert that was
        already acknowledged is not opened again.
        """
        alert = self._repository.latest_for(intersection_id, kind)
        if alert is None:
            self._repository.add_active(intersection_id, kind, since)
        elif not alert.ongoing:
            alert.ongoing = True
            self._repository.update(alert)

    def _start(self, intersection_id: int, kind: AlertKind, at: datetime) -> None:
        """Open an alert, or reuse the one still waiting for acknowledgement."""
        alert = self._repository.latest_for(intersection_id, kind)
        if alert is None or alert.status is AlertStatus.ACKNOWLEDGED:
            self._repository.add_active(intersection_id, kind, at)
        else:
            alert.ongoing = True
            self._repository.update(alert)

    def _end(self, intersection_id: int, kind: AlertKind) -> None:
        alert = self._repository.latest_for(intersection_id, kind)
        if alert is not None:
            alert.ongoing = False
            self._repository.update(alert)
