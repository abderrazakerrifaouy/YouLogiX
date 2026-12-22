from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.features.parcels.policy import ParcelStatus
from app.shared.schema import Identifier


class PublicParcelStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: ParcelStatus
    last_updated_at: datetime
    destination_city: str


class HistoryRead(BaseModel):
    id: Identifier
    parcel_id: Identifier
    old_status: ParcelStatus | None
    new_status: ParcelStatus
    changed_at: datetime
    driver_id: Identifier | None


class TrackingStep(BaseModel):
    status: ParcelStatus
    changed_at: datetime


class TrackingRead(BaseModel):
    parcel_id: Identifier
    status: ParcelStatus
    steps: list[TrackingStep] = Field(min_length=1)


class HistoryList(BaseModel):
    """Journal intégral d'un colis, de sa création à sa livraison."""

    items: list[HistoryRead] = Field(min_length=1, max_length=5)
