from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from smart_junctions.event_log.domain.entry import Entry, StoredEntry


@dataclass(frozen=True)
class EntryFilter:
    """Which entries to return. None means no limit."""

    intersection_id: int | None = None
    start: datetime | None = None  # Included.
    end: datetime | None = None  # Not included.


class EntryRepository(Protocol):
    def add(self, entry: Entry) -> None: ...

    def find(self, filter: EntryFilter, limit: int) -> list[StoredEntry]:
        """Return up to limit matching entries, newest first."""
        ...
