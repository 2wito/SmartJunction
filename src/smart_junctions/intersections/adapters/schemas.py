from datetime import datetime

from pydantic import BaseModel, ConfigDict

from smart_junctions.intersections.domain.intersection import (
    IntersectionStatus,
    TrafficLevel,
)


class IntersectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    status: IntersectionStatus
    traffic_level: TrafficLevel
    updated_at: datetime


class StatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: IntersectionStatus


class TrafficUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    traffic_level: TrafficLevel
