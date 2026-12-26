from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TrafficBecameHigh:
    """An intersection's traffic level moved from LOW or MED to HIGH."""

    intersection_id: int
    occurred_at: datetime
