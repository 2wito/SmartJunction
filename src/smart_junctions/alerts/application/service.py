from smart_junctions.alerts.application.ports import AlertRepository
from smart_junctions.alerts.domain.alert import Alert, AlertStatus
from smart_junctions.shared.events import TrafficBecameHigh, TrafficLeftHigh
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

    def on_traffic_became_high(self, event: TrafficBecameHigh) -> None:
        """Open an alert, or reuse the one still waiting for acknowledgement.

        Runs inside the publisher's transaction.
        """
        alert = self._repository.latest_for(event.intersection_id)
        if alert is None or alert.status is AlertStatus.ACKNOWLEDGED:
            self._repository.add_active(event.intersection_id, event.occurred_at)
        else:
            alert.traffic_high = True
            self._repository.update(alert)

    def on_traffic_left_high(self, event: TrafficLeftHigh) -> None:
        """Record that traffic dropped. Runs inside the publisher's transaction."""
        alert = self._repository.latest_for(event.intersection_id)
        if alert is not None:
            alert.traffic_high = False
            self._repository.update(alert)
