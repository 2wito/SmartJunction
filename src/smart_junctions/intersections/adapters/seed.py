from datetime import datetime

from smart_junctions.intersections.application.ports import IntersectionRepository
from smart_junctions.intersections.domain.intersection import (
    Intersection,
    IntersectionStatus,
    TrafficLevel,
)

# No HIGH here: seeding bypasses the domain event, so no alert would be created.
DEMO_INTERSECTIONS = [
    ("צומת הרצל", IntersectionStatus.ONLINE, TrafficLevel.LOW),
    ("צומת ויצמן", IntersectionStatus.ONLINE, TrafficLevel.MED),
    ("צומת הנשיא", IntersectionStatus.ONLINE, TrafficLevel.LOW),
    ("צומת התחנה", IntersectionStatus.ONLINE, TrafficLevel.MED),
    ("צומת הנמל", IntersectionStatus.OFFLINE, TrafficLevel.LOW),
]


def seed_if_empty(repository: IntersectionRepository, at: datetime) -> None:
    """Add demo intersections only when there are none. Call in a transaction."""
    if repository.list_all():
        return
    for id, (name, status, traffic_level) in enumerate(DEMO_INTERSECTIONS, start=1):
        repository.save(Intersection(id, name, status, traffic_level, at))
