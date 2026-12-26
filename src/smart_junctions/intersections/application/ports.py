from typing import Protocol

from smart_junctions.intersections.domain.intersection import Intersection


class IntersectionRepository(Protocol):
    def list_all(self) -> list[Intersection]:
        """Return all intersections, ordered by id."""
        ...

    def get(self, intersection_id: int) -> Intersection | None: ...

    def save(self, intersection: Intersection) -> None:
        """Insert the intersection, or update it if its id already exists."""
        ...
