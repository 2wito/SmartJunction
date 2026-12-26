from datetime import datetime

from pydantic import BaseModel, ConfigDict

from smart_junctions.alerts.domain.alert import AlertStatus


class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    intersection_id: int
    status: AlertStatus
    created_at: datetime
    acknowledged_at: datetime | None
