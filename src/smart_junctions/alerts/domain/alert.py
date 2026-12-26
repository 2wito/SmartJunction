from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class AlertStatus(StrEnum):
    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"


class AlertKind(StrEnum):
    HIGH_TRAFFIC = "HIGH_TRAFFIC"
    OFFLINE = "OFFLINE"


@dataclass
class Alert:
    id: int
    intersection_id: int
    kind: AlertKind
    status: AlertStatus
    created_at: datetime
    acknowledged_at: datetime | None
    ongoing: bool  # Whether the problem that opened the alert still exists.

    def acknowledge(self, at: datetime) -> None:
        """Mark as acknowledged. Repeating it keeps the first time."""
        if self.status is AlertStatus.ACKNOWLEDGED:
            return
        self.status = AlertStatus.ACKNOWLEDGED
        self.acknowledged_at = at
