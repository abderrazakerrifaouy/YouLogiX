"""Réutilise les fixtures PostgreSQL protégées du projet."""

import pytest
from sqlalchemy.orm import Session

from app.core.dependencies import get_parcel_service
from app.core.models import Recipient, Sender, Zone
from app.features.parcels.schema import ParcelCreate
from app.features.parcels.service import ParcelService


@pytest.fixture
def parcels(db: Session) -> ParcelService:
    return get_parcel_service(db)


@pytest.fixture
def shipment(sender: Sender, recipient: Recipient, zone: Zone) -> ParcelCreate:
    return ParcelCreate.model_validate(
        {
            "sender_id": sender.id,
            "recipient_id": recipient.id,
            "zone_id": zone.id,
            "description": "Livres",
            "weight_kg": "1.250",
            "destination_city": "Safi",
        }
    )
