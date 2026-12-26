from datetime import datetime
from typing import Protocol

from smart_junctions.alerts.domain.alert import Alert


class AlertRepository(Protocol):
    def get(self, alert_id: int) -> Alert | None: ...

    def latest_for(self, intersection_id: int) -> Alert | None:
        """Return the newest alert of an intersection, whatever its status."""
        ...

    def add_active(self, intersection_id: int, created_at: datetime) -> Alert:
        """Store a new active alert and return it with its assigned id."""
        ...

    def update(self, alert: Alert) -> None:
        """Store the changed state of an existing alert."""
        ...

    def list_active(self) -> list[Alert]:
        """Return alerts that still need attention.

        These are the unacknowledged alerts, then the acknowledged ones whose
        traffic is still HIGH, each newest first.
        """
        ...
