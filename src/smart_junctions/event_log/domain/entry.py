from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class EntryType(StrEnum):
    TRAFFIC_CHANGED = "TRAFFIC_CHANGED"
    WENT_OFFLINE = "WENT_OFFLINE"
    CAME_ONLINE = "CAME_ONLINE"


@dataclass(frozen=True)
class Entry:
    """Something that happened to an intersection. Never changed afterwards."""

    intersection_id: int
    type: EntryType
    occurred_at: datetime
    previous_level: str | None = None
    current_level: str | None = None


@dataclass(frozen=True)
class StoredEntry(Entry):
    id: int = 0
