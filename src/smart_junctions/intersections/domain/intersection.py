from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from smart_junctions.shared.events import (
    IntersectionCameOnline,
    IntersectionWentOffline,
    TrafficBecameHigh,
    TrafficLeftHigh,
)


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

    def change_status(
        self, status: IntersectionStatus, at: datetime
    ) -> IntersectionWentOffline | IntersectionCameOnline | None:
        """Change the status, keeping the last known traffic level.

        Return an event only when the status is different.
        """
        changed = status is not self.status
        self.status = status
        self.updated_at = at

        if not changed:
            return None
        if status is IntersectionStatus.OFFLINE:
            return IntersectionWentOffline(intersection_id=self.id, occurred_at=at)
        return IntersectionCameOnline(intersection_id=self.id, occurred_at=at)

    def report_traffic(
        self, level: TrafficLevel, at: datetime
    ) -> TrafficBecameHigh | TrafficLeftHigh | None:
        """Record a traffic level. Return an event only on a move to or from HIGH."""
        if self.status is IntersectionStatus.OFFLINE:
            raise IntersectionOfflineError(self.id)

        was_high = self.traffic_level is TrafficLevel.HIGH
        is_high = level is TrafficLevel.HIGH
        self.traffic_level = level
        self.updated_at = at

        if is_high and not was_high:
            return TrafficBecameHigh(intersection_id=self.id, occurred_at=at)
        if was_high and not is_high:
            return TrafficLeftHigh(intersection_id=self.id, occurred_at=at)
        return None
