from datetime import datetime

from pydantic import BaseModel, ConfigDict

from smart_junctions.event_log.domain.entry import EntryType


class EntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    intersection_id: int
    type: EntryType
    occurred_at: datetime
    previous_level: str | None
    current_level: str | None


class EntryPageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: list[EntryResponse]
    has_more: bool
