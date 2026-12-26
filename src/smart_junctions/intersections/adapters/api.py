from collections.abc import Callable, Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from smart_junctions.intersections.adapters.schemas import (
    IntersectionResponse,
    StatusUpdate,
    TrafficUpdate,
)
from smart_junctions.intersections.application.service import (
    IntersectionNotFoundError,
    IntersectionService,
)
from smart_junctions.intersections.domain.intersection import IntersectionOfflineError
from smart_junctions.shared.api import PathId

Responses = dict[int | str, dict[str, Any]]

NOT_FOUND: Responses = {404: {"description": "Intersection not found"}}
OFFLINE: Responses = {409: {"description": "Intersection is offline"}}


def create_router(
    get_service: Callable[[], Iterator[IntersectionService]],
) -> APIRouter:
    router = APIRouter(prefix="/intersections", tags=["intersections"])
    Service = Annotated[IntersectionService, Depends(get_service)]

    @router.get("", response_model=list[IntersectionResponse])
    def list_intersections(service: Service):
        return service.list_all()

    @router.patch(
        "/{intersection_id}/status",
        response_model=IntersectionResponse,
        responses=NOT_FOUND,
    )
    def update_status(intersection_id: PathId, body: StatusUpdate, service: Service):
        try:
            return service.change_status(intersection_id, body.status)
        except IntersectionNotFoundError as error:
            raise HTTPException(404, str(error)) from error

    @router.patch(
        "/{intersection_id}/traffic",
        response_model=IntersectionResponse,
        responses=NOT_FOUND | OFFLINE,
    )
    def update_traffic(intersection_id: PathId, body: TrafficUpdate, service: Service):
        try:
            return service.report_traffic(intersection_id, body.traffic_level)
        except IntersectionNotFoundError as error:
            raise HTTPException(404, str(error)) from error
        except IntersectionOfflineError as error:
            raise HTTPException(409, str(error)) from error

    return router
