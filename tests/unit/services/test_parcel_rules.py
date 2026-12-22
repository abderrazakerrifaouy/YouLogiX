"""Règles du colis et de son journal sans base de données."""

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import Mock

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.errors import (
    BusinessValidationError,
    ConflictError,
    DriverZoneMismatchError,
    ForbiddenError,
    InvalidStatusTransitionError,
    ParcelNotAssignedError,
    ParcelNotFoundError,
)
from app.core.identity import ActorContext, Role
from app.core.models import Driver, Parcel, StatusHistory
from app.features.drivers.repository import DriverRepository
from app.features.notifications.repository import NotificationRepository
from app.features.parcels.mapper import to_visible
from app.features.parcels.policy import ParcelStatus
from app.features.parcels.repository import ParcelRepository
from app.features.parcels.schema import ParcelCreate, ParcelPatch
from app.features.parcels.service import ParcelService
from app.features.recipients.repository import RecipientRepository
from app.features.senders.repository import SenderRepository
from app.features.tracking.mapper import to_public_status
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


def test_creation_assignment_and_collection(service: ParcelService, db: Mock) -> None:
    history = service.history.repository
    assert isinstance(history, Mock)
    assert isinstance(service.parcels, Mock)
    assert isinstance(service.notifications, Mock)
    events: list[StatusHistory] = []

    def insert(parcel: Parcel) -> Parcel:
        parcel.id = 7
        parcel.created_at = datetime.now(UTC)
        return parcel

    def update(parcel: Parcel, changes: dict) -> Parcel:
        for name, value in changes.items():
            setattr(parcel, name, value)
        return parcel

    def record(event: StatusHistory) -> StatusHistory:
        events.append(event)
        event.id = len(events)
        event.changed_at = datetime.now(UTC)
        return event

    history.get_latest_status.side_effect = lambda _: events[-1] if events else None
    history.create.side_effect = record
    service.parcels.create.side_effect = insert
    service.parcels.update.side_effect = update
    created = service.create(
        ParcelCreate(
            sender_id=3,
            recipient_id=4,
            zone_id=1,
            description="Livres",
            destination_city="Safi",
            weight_kg=Decimal(1),
        )
    )
    service.parcels.lock_by_id.return_value = service.parcels.create.call_args.args[0]
    assert created.status == "created" and created.driver_id is None
    assert events[0].old_status is events[0].driver_id is None
    assert events[0].new_status == "created"
    db.commit.assert_called_once()
    service.notifications.create.assert_not_called()
    assert service.assign_driver(7, 2).driver_id == 2
    assert len(events) == 1
    actor = ActorContext(role=Role.DRIVER, profile_id=2)
    for _ in range(2):
        assert service.change_status(7, "collected", actor=actor).status == "collected"
    assert len(events) == 2
    assert (events[1].old_status, events[1].new_status, events[1].driver_id) == (
        "created",
        "collected",
        2,
    )
    service.notifications.create.assert_called_once()
    notification = service.notifications.create.call_args.args[0]
    assert (notification.sender_id, notification.history_id) == (3, events[1].id)


def test_parcel_and_public_mappers(parcel: Parcel) -> None:
    for role, profile, hidden in [
        (Role.SENDER, 3, {"driver_id"}),
        (Role.DRIVER, 2, {"sender_id", "recipient_id"}),
    ]:
        actor = ActorContext(role=role, profile_id=profile)
        assert not hidden.intersection(to_visible(parcel, actor).model_dump())
    event = StatusHistory(
        id=9,
        parcel_id=7,
        new_status="collected",
        driver_id=2,
        changed_at=datetime.now(UTC),
    )
    assert to_public_status(event, "Safi").model_dump() == {
        "status": "collected",
        "destination_city": "Safi",
        "last_updated_at": event.changed_at,
    }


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


def test_reassignment_during_lock_prevents_write(
    service: ParcelService, parcel: Parcel, db: Mock
) -> None:
    assert isinstance(service.parcels, Mock)
    assert isinstance(service.notifications, Mock)
    assert isinstance(service.history.repository, Mock)
    service.parcels.lock_by_id.return_value = Parcel(id=parcel.id, driver_id=9)
    actor = ActorContext(role=Role.DRIVER, profile_id=2)
    with pytest.raises(ParcelNotFoundError):
        service.change_status(parcel.id, "collected", actor=actor)
    service.parcels.lock_by_id.assert_called_once_with(parcel.id, driver_id=2)
    with pytest.raises(ConflictError):
        service.change_status(parcel.id, "collected")
    service.parcels.update.assert_not_called()
    service.history.repository.create.assert_not_called()
    service.notifications.create.assert_not_called()
    assert db.rollback.call_count == 2


def test_status_and_tracking_access(service: ParcelService) -> None:
    sender = ActorContext(role=Role.SENDER, profile_id=3)
    driver = ActorContext(role=Role.DRIVER, profile_id=2)
    with pytest.raises(ForbiddenError):
        service.change_status(7, "collected", actor=sender)
    with pytest.raises(ForbiddenError):
        service.get_tracking(7, actor=driver)
    with pytest.raises(ForbiddenError):
        service.create(
            ParcelCreate(
                sender_id=3,
                recipient_id=4,
                zone_id=1,
                description="Livres",
                destination_city="Safi",
                weight_kg=Decimal(1),
            ),
            actor=driver,
        )


def test_inconsistent_history_is_never_invented(
    service: ParcelService, parcel: Parcel
) -> None:
    repo = service.history.repository
    assert isinstance(repo, Mock)
    repo.get_latest_status.return_value = None
    repo.get_by_parcel_id.return_value = []
    with pytest.raises(ParcelNotFoundError):
        service.history.get_public_status(parcel.id)
    with pytest.raises(ConflictError):
        service.get_tracking(parcel.id)
    parcel.status = "collected"
    with pytest.raises(InvalidStatusTransitionError):
        service.history.add_history(parcel, ParcelStatus.CREATED)
    repo.get_latest_status.return_value = StatusHistory(new_status="created")
    parcel.driver_id = None
    with pytest.raises(ParcelNotAssignedError):
        service.history.add_history(parcel, ParcelStatus.CREATED)
    repo.create.assert_not_called()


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
