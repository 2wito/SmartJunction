from smart_junctions.alerts.application.ports import AlertRepository
from smart_junctions.alerts.domain.alert import Alert
from smart_junctions.shared.events import TrafficBecameHigh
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
        """Open an alert unless the intersection already has an active one.

        Runs inside the publisher's transaction.
        """
        if not self._repository.has_active(event.intersection_id):
            self._repository.add_active(event.intersection_id, event.occurred_at)
