from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import Field

from app.features.parcels.policy import ParcelStatus, Priority
from app.shared.schema import Identifier, InputSchema, PatchSchema, ShortText

Description = Annotated[str, Field(min_length=1, max_length=500)]
Weight = Annotated[Decimal, Field(gt=0, lt=1_000_000, max_digits=9, decimal_places=3)]


class ParcelCreate(InputSchema):
    sender_id: Identifier
    recipient_id: Identifier
    zone_id: Identifier
    description: Description
    weight_kg: Weight
    destination_city: ShortText
    priority: Priority = Priority.NORMAL


class ParcelPatch(PatchSchema):
    description: Description | None = None
    weight_kg: Weight | None = None
    zone_id: Identifier | None = None
    destination_city: ShortText | None = None
    priority: Priority | None = None


class ParcelRead(ParcelCreate):
    id: Identifier
    driver_id: Identifier | None
    status: ParcelStatus
    created_at: datetime
    archived_at: datetime | None
