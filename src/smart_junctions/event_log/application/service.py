from dataclasses import dataclass

from smart_junctions.event_log.application.ports import EntryFilter, EntryRepository
from smart_junctions.event_log.domain.entry import Entry, EntryType, StoredEntry
from smart_junctions.shared.events import (
    IntersectionCameOnline,
    IntersectionWentOffline,
    TrafficChanged,
)


@dataclass(frozen=True)
class EntryPage:
    items: list[StoredEntry]
    has_more: bool


class EventLogService:
    def __init__(self, repository: EntryRepository) -> None:
        self._repository = repository

    def find(self, filter: EntryFilter, limit: int) -> EntryPage:
        # One extra entry tells whether there are more.
        entries = self._repository.find(filter, limit + 1)
        return EntryPage(items=entries[:limit], has_more=len(entries) > limit)

    # The methods below run inside the publisher's transaction.

    def on_traffic_changed(self, event: TrafficChanged) -> None:
        self._repository.add(
            Entry(
                event.intersection_id,
                EntryType.TRAFFIC_CHANGED,
                event.occurred_at,
                event.previous_level,
                event.current_level,
            )
        )

    def on_intersection_went_offline(self, event: IntersectionWentOffline) -> None:
        self._repository.add(
            Entry(event.intersection_id, EntryType.WENT_OFFLINE, event.occurred_at)
        )

    def on_intersection_came_online(self, event: IntersectionCameOnline) -> None:
        self._repository.add(
            Entry(event.intersection_id, EntryType.CAME_ONLINE, event.occurred_at)
        )
