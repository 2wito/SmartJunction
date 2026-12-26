from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class AlertStatus(StrEnum):
    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"


@dataclass
class Alert:
    id: int
    intersection_id: int
    status: AlertStatus
    created_at: datetime
    acknowledged_at: datetime | None
    traffic_high: bool  # Whether the traffic that opened the alert is still HIGH.

    def acknowledge(self, at: datetime) -> None:
        """Mark as acknowledged. Repeating it keeps the first time."""
        if self.status is AlertStatus.ACKNOWLEDGED:
            return
        self.status = AlertStatus.ACKNOWLEDGED
        self.acknowledged_at = at
