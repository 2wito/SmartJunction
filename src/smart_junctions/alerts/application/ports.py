from datetime import datetime
from typing import Protocol

from smart_junctions.alerts.domain.alert import Alert


class AlertRepository(Protocol):
    def get(self, alert_id: int) -> Alert | None: ...

    def has_active(self, intersection_id: int) -> bool: ...

    def add_active(self, intersection_id: int, created_at: datetime) -> Alert:
        """Store a new active alert and return it with its assigned id."""
        ...

    def update(self, alert: Alert) -> None:
        """Store the status and acknowledgement time of an existing alert."""
        ...

    def list_active(self) -> list[Alert]:
        """Return active alerts, newest first."""
        ...
