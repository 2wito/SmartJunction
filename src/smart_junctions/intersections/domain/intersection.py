from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from smart_junctions.shared.events import TrafficBecameHigh


class IntersectionStatus(StrEnum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"


class TrafficLevel(StrEnum):
    LOW = "LOW"
    MED = "MED"
    HIGH = "HIGH"


class IntersectionOfflineError(Exception):
    def __init__(self, intersection_id: int) -> None:
        super().__init__(f"Intersection {intersection_id} is offline")
        self.intersection_id = intersection_id


@dataclass
class Intersection:
    id: int
    name: str
    status: IntersectionStatus
    traffic_level: TrafficLevel
    updated_at: datetime

    def change_status(self, status: IntersectionStatus, at: datetime) -> None:
        """Change the status, keeping the last known traffic level."""
        self.status = status
        self.updated_at = at

    def report_traffic(
        self, level: TrafficLevel, at: datetime
    ) -> TrafficBecameHigh | None:
        """Record a traffic level and return an event only on a move to HIGH."""
        if self.status is IntersectionStatus.OFFLINE:
            raise IntersectionOfflineError(self.id)

        became_high = (
            level is TrafficLevel.HIGH and self.traffic_level is not TrafficLevel.HIGH
        )
        self.traffic_level = level
        self.updated_at = at

        if became_high:
            return TrafficBecameHigh(intersection_id=self.id, occurred_at=at)
        return None
