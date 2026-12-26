from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TrafficChanged:
    """An intersection's traffic level is different from the previous report."""

    intersection_id: int
    previous_level: str
    current_level: str
    occurred_at: datetime


@dataclass(frozen=True)
class TrafficBecameHigh:
    """An intersection's traffic level moved from LOW or MED to HIGH."""

    intersection_id: int
    occurred_at: datetime


@dataclass(frozen=True)
class TrafficLeftHigh:
    """An intersection's traffic level moved from HIGH to LOW or MED."""

    intersection_id: int
    occurred_at: datetime


@dataclass(frozen=True)
class IntersectionWentOffline:
    """An intersection's status moved from ONLINE to OFFLINE."""

    intersection_id: int
    occurred_at: datetime


@dataclass(frozen=True)
class IntersectionCameOnline:
    """An intersection's status moved from OFFLINE to ONLINE."""

    intersection_id: int
    occurred_at: datetime
