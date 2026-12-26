from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from smart_junctions.alerts.adapters.schemas import AlertResponse
from smart_junctions.alerts.application.service import (
    AlertNotFoundError,
    AlertService,
)
from smart_junctions.shared.api import PathId


def create_router(get_service: Callable[[], Iterator[AlertService]]) -> APIRouter:
    router = APIRouter(prefix="/alerts", tags=["alerts"])
    Service = Annotated[AlertService, Depends(get_service)]

    @router.get("/active", response_model=list[AlertResponse])
    def list_active_alerts(service: Service):
        return service.list_active()

    @router.post(
        "/{alert_id}/acknowledge",
        response_model=AlertResponse,
        responses={404: {"description": "Alert not found"}},
    )
    def acknowledge_alert(alert_id: PathId, service: Service):
        try:
            return service.acknowledge(alert_id)
        except AlertNotFoundError as error:
            raise HTTPException(404, str(error)) from error

    return router
