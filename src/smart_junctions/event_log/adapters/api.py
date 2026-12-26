from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import AwareDatetime

from smart_junctions.event_log.adapters.schemas import EntryPageResponse
from smart_junctions.event_log.application.ports import EntryFilter
from smart_junctions.event_log.application.service import EventLogService

MAX_ENTRIES = 500


def create_router(get_service: Callable[[], Iterator[EventLogService]]) -> APIRouter:
    router = APIRouter(prefix="/log", tags=["log"])
    Service = Annotated[EventLogService, Depends(get_service)]

    @router.get("", response_model=EntryPageResponse)
    def find_entries(
        service: Service,
        intersection_id: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
        start: Annotated[
            AwareDatetime | None, Query(description="Include events from this time")
        ] = None,
        end: Annotated[
            AwareDatetime | None, Query(description="Only events before this time")
        ] = None,
        limit: Annotated[int, Query(ge=1, le=MAX_ENTRIES)] = 50,
    ):
        """Return intersection events, newest first."""
        filter = EntryFilter(intersection_id, _to_utc(start), _to_utc(end))
        return service.find(filter, limit)

    return router


def _to_utc(value: datetime | None) -> datetime | None:
    try:
        return value and value.astimezone(UTC)
    except OverflowError as error:  # For example year 1 with a positive offset.
        raise HTTPException(422, "Time is out of range") from error
