"""Règles du colis et de son journal sans base de données."""

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.errors import (
    BusinessValidationError,
    DriverZoneMismatchError,
    InvalidStatusTransitionError,
    ParcelNotAssignedError,
    ParcelNotFoundError,
)
from app.core.models import Driver, Parcel, StatusHistory
from app.features.drivers.repository import DriverRepository
from app.features.notifications.repository import NotificationRepository
from app.features.parcels.policy import ParcelStatus
from app.features.parcels.repository import ParcelRepository
from app.features.parcels.schema import ParcelCreate, ParcelPatch
from app.features.parcels.service import ParcelService
from app.features.recipients.repository import RecipientRepository
from app.features.senders.repository import SenderRepository
from app.features.tracking.repository import StatusHistoryRepository
from app.features.tracking.service import StatusHistoryService
from app.features.zones.repository import ZoneRepository


@pytest.fixture
def db() -> Mock:
    return Mock(spec=Session)


@pytest.fixture
def parcel() -> Parcel:
    return Parcel(
        id=7,
        zone_id=1,
        sender_id=3,
        recipient_id=4,
        driver_id=2,
        status="created",
        description="Livres",
        priority="normal",
        destination_city="Safi",
        weight_kg=Decimal(1),
        created_at=datetime.now(UTC),
    )


@pytest.fixture
def service(db: Mock, parcel: Parcel) -> ParcelService:
    parcels = Mock(spec=ParcelRepository, session=db)
    parcels.get_by_id.return_value = parcels.lock_by_id.return_value = parcel
    drivers = Mock(spec=DriverRepository, session=db)
    drivers.lock_by_id.return_value = Driver(id=2, zone_id=1)
    history = Mock(spec=StatusHistoryRepository, session=db)
    history.get_latest_status.return_value = StatusHistory(new_status="created")
    return ParcelService(
        parcels,
        Mock(spec=SenderRepository, session=db),
        Mock(spec=RecipientRepository, session=db),
        Mock(spec=ZoneRepository, session=db),
        drivers,
        StatusHistoryService(history, parcels),
        Mock(spec=NotificationRepository, session=db),
    )


def test_history_creates_without_commit(db: Mock, parcel: Parcel) -> None:
    history = Mock(spec=StatusHistoryRepository, session=db)
    history.get_latest_status.return_value = None
    history.create.return_value = StatusHistory(
        id=1, parcel_id=7, new_status="created", changed_at=datetime.now(UTC)
    )
    service = StatusHistoryService(history, Mock(session=db))
    event = service.add_history(parcel, old_status=None)
    assert event.old_status is event.driver_id is None
    assert history.create.call_args.args[0].driver_id is None
    db.commit.assert_not_called()
    with pytest.raises(ValueError):
        StatusHistoryService(history, Mock(session=Mock(spec=Session)))


def test_repeated_status_has_no_side_effect(service: ParcelService) -> None:
    assert service.change_status(7, "created").status == ParcelStatus.CREATED
    assert service.assign_driver(7, 2).driver_id == 2
    assert isinstance(service.parcels, Mock)
    assert isinstance(service.history.repository, Mock)
    assert isinstance(service.notifications, Mock)
    service.parcels.update.assert_not_called()
    service.history.repository.create.assert_not_called()
    service.notifications.create.assert_not_called()


def test_status_requires_valid_transition_and_driver(
    service: ParcelService, parcel: Parcel
) -> None:
    with pytest.raises(BusinessValidationError):
        service.change_status(7, "missing")
    with pytest.raises(InvalidStatusTransitionError):
        service.change_status(7, "in_transit")
    parcel.driver_id = None
    with pytest.raises(ParcelNotAssignedError):
        service.change_status(7, "collected")
    parcel.zone_id = 9
    with pytest.raises(DriverZoneMismatchError):
        service.assign_driver(7, 2)


def test_missing_parcel(db: Mock) -> None:
    parcels = Mock(spec=ParcelRepository, session=db)
    parcels.exists.return_value = False
    history = StatusHistoryService(Mock(session=db), parcels)
    with pytest.raises(ParcelNotFoundError):
        history.get_last_status(8)


@pytest.mark.parametrize(
    "field", ["status", "driver_id", "sender_id", "recipient_id", "archived_at"]
)
def test_protected_fields(field: str) -> None:
    with pytest.raises(ValidationError):
        ParcelPatch.model_validate({field: 1, "description": "Test"})


@pytest.mark.parametrize("weight", ["0", "-1", "0.0001", "1000000", "NaN"])
def test_invalid_weight(weight: str) -> None:
    with pytest.raises(ValidationError):
        ParcelCreate(
            sender_id=1,
            recipient_id=1,
            zone_id=1,
            description="Livres",
            weight_kg=Decimal(weight),
            destination_city="Safi",
        )
