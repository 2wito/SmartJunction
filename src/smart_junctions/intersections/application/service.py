from smart_junctions.intersections.application.ports import IntersectionRepository
from smart_junctions.intersections.domain.intersection import (
    Intersection,
    IntersectionStatus,
    TrafficLevel,
)
from smart_junctions.shared.events import TrafficChanged
from smart_junctions.shared.ports import Clock, EventPublisher, TransactionFactory


class IntersectionNotFoundError(Exception):
    def __init__(self, intersection_id: int) -> None:
        super().__init__(f"Intersection {intersection_id} was not found")
        self.intersection_id = intersection_id


class IntersectionService:
    def __init__(
        self,
        repository: IntersectionRepository,
        transaction: TransactionFactory,
        clock: Clock,
        publish: EventPublisher,
    ) -> None:
        self._repository = repository
        self._transaction = transaction
        self._clock = clock
        self._publish = publish

    def list_all(self) -> list[Intersection]:
        return self._repository.list_all()

    def change_status(
        self, intersection_id: int, status: IntersectionStatus
    ) -> Intersection:
        with self._transaction():
            intersection = self._get(intersection_id)
            event = intersection.change_status(status, at=self._clock())
            self._repository.save(intersection)
            if event is not None:
                self._publish(event)
        return intersection

    def report_traffic(self, intersection_id: int, level: TrafficLevel) -> Intersection:
        with self._transaction():
            intersection = self._get(intersection_id)
            previous, now = intersection.traffic_level, self._clock()
            event = intersection.report_traffic(level, at=now)
            self._repository.save(intersection)
            if level is not previous:
                self._publish(TrafficChanged(intersection_id, previous, level, now))
            if event is not None:
                self._publish(event)
        return intersection

    def _get(self, intersection_id: int) -> Intersection:
        intersection = self._repository.get(intersection_id)
        if intersection is None:
            raise IntersectionNotFoundError(intersection_id)
        return intersection
