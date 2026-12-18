from decimal import Decimal
from unittest.mock import patch

import pytest
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_driver_service,
    get_recipient_service,
    get_sender_service,
    get_zone_service,
)
from app.core.errors import (
    BusinessValidationError,
    ConflictError,
    DriverNotFoundError,
    DriverZoneMismatchError,
    InvalidStatusTransitionError,
    ParcelAlreadyDeliveredError,
    ParcelNotAssignedError,
    ParcelNotDeletableError,
    ParcelNotEditableError,
    ParcelNotFoundError,
    RecipientNotFoundError,
    ResourceInUseError,
    SenderNotFoundError,
    ZoneNotFoundError,
)
from app.core.models import Driver, StatusHistory
from app.features.drivers.schema import DriverPatch
from app.features.parcels.policy import ParcelStatus, Priority
from app.features.parcels.schema import ParcelCreate, ParcelPatch
from app.features.parcels.service import ParcelService
from app.features.senders.schema import SenderCreate
from app.features.zones.schema import ZoneCreate


def test_full_lifecycle_and_idempotence(
    db: Session,
    parcels: ParcelService,
    shipment: ParcelCreate,
    driver: Driver,
) -> None:
    driver_id = driver.id
    with patch.object(db, "commit", wraps=db.commit) as commit:
        created = parcels.create(shipment)
        commit.assert_called_once()
    key = created.id
    assert created.status == "created" and created.priority == "normal"
    assert created.driver_id is None
    first = parcels.history.get_last_status(key)
    assert first is not None and first.new_status == "created"
    assert first.old_status is first.driver_id is None
    assert first.changed_at.tzinfo is not None
    with pytest.raises(ParcelNotAssignedError):
        parcels.change_status(key, "collected")
    assigned = parcels.assign_driver(key, driver_id)
    assert assigned.status == "created"
    assert parcels.assign_driver(key, driver_id) == assigned
    assert parcels.history.get_by_parcel_id(key) == [first]
    assert parcels.notifications.count_by_parcel_id(key) == 0
    with pytest.raises(InvalidStatusTransitionError):
        parcels.change_status(key, "in_stock")
    with pytest.raises(ConflictError):
        parcels.change_status(key, "collected", driver_id=driver_id + 1)
    for target in list(ParcelStatus)[1:]:
        with patch.object(db, "commit", wraps=db.commit) as commit:
            result = parcels.change_status(key, target, driver_id=driver_id)
            commit.assert_called_once()
        assert result.status == target
        assert parcels.change_status(key, target) == result
    events = parcels.history.get_by_parcel_id(key)
    assert [row.new_status for row in events] == list(ParcelStatus)
    assert [row.old_status for row in events] == [None, *list(ParcelStatus)[:-1]]
    assert all(row.driver_id == driver_id for row in events[1:])
    assert parcels.history.get_all(offset=1, limit=2) == events[1:3]
    assert parcels.history.get_last_status(key) == events[-1]
    assert (
        parcels.history.get_by_parcel_id(key, direction="desc", limit=1) == events[-1:]
    )
    notes = parcels.notifications.get_by_parcel_id(key, direction="asc")
    assert [note.history_id for note in notes] == [row.id for row in events[1:]]
    assert all(note.sender_id == shipment.sender_id for note in notes)
    tracking = parcels.get_tracking(key)
    assert [step.status for step in tracking.steps] == list(ParcelStatus)
    assert tracking.status == "delivered"
    assert "driver_id" not in tracking.model_dump_json()
    with pytest.raises(InvalidStatusTransitionError):
        parcels.change_status(key, "in_transit")
    with pytest.raises(ParcelAlreadyDeliveredError):
        parcels.update(key, ParcelPatch(description="Autre"))
    with pytest.raises(ParcelAlreadyDeliveredError):
        parcels.assign_driver(key, driver_id)
    with pytest.raises(ParcelNotDeletableError):
        parcels.delete(key)
    other = get_zone_service(db).create(ZoneCreate(name="B", postal_code="2"))
    drivers = get_driver_service(db)
    assert drivers.assign_zone(driver_id, other.id).zone_id == other.id
    with pytest.raises(ResourceInUseError):
        drivers.delete(driver_id)


def test_assignment_and_zone_changes(
    db: Session, parcels: ParcelService, shipment: ParcelCreate, driver: Driver
) -> None:
    drivers = get_driver_service(db)
    driver_id = driver.id
    key = parcels.create(shipment).id
    other = get_zone_service(db).create(ZoneCreate(name="Port", postal_code="2"))
    drivers.assign_zone(driver_id, other.id)
    with pytest.raises(DriverZoneMismatchError):
        parcels.assign_driver(key, driver_id)
    with pytest.raises(DriverNotFoundError):
        parcels.assign_driver(key, 999999)
    with pytest.raises(ZoneNotFoundError):
        parcels.update(key, ParcelPatch(zone_id=999999))
    updated = parcels.update(key, ParcelPatch(zone_id=other.id))
    assert updated.weight_kg == shipment.weight_kg
    parcels.assign_driver(key, driver_id)
    with pytest.raises(ResourceInUseError):
        drivers.delete(driver_id)
    with pytest.raises(ResourceInUseError):
        drivers.assign_zone(driver_id, shipment.zone_id)
    with pytest.raises(ResourceInUseError):
        drivers.update(driver_id, DriverPatch(zone_id=shipment.zone_id, phone="2"))
    with pytest.raises(DriverZoneMismatchError):
        parcels.update(key, ParcelPatch(zone_id=shipment.zone_id))
    with pytest.raises(ParcelNotDeletableError):
        parcels.delete(key)
    assert parcels.assign_driver(key, None).driver_id is None
    parcels.assign_driver(key, driver_id)
    parcels.change_status(key, "collected")
    with pytest.raises(ParcelNotEditableError):
        parcels.assign_driver(key, None)
    with pytest.raises(InvalidStatusTransitionError):
        parcels.change_status(key, "created")


def test_archive_keeps_references(
    db: Session,
    parcels: ParcelService,
    shipment: ParcelCreate,
) -> None:
    assert shipment.sender_id is not None and shipment.recipient_id is not None
    key = parcels.create(shipment).id
    parcels.delete(key)
    assert parcels.get_all() == []
    assert parcels.get_all(include_archived=True)[0].archived_at is not None
    assert len(parcels.history.get_by_parcel_id(key)) == 1
    with pytest.raises(ParcelNotFoundError):
        parcels.get_tracking(key)
    with pytest.raises(ParcelNotFoundError):
        parcels.delete(key)
    with pytest.raises(ResourceInUseError):
        get_zone_service(db).delete(shipment.zone_id)
    with pytest.raises(ResourceInUseError):
        get_sender_service(db).delete(shipment.sender_id)
    with pytest.raises(ResourceInUseError):
        get_recipient_service(db).delete(shipment.recipient_id)


@pytest.mark.parametrize(
    "field,error",
    [
        ("sender_id", SenderNotFoundError),
        ("recipient_id", RecipientNotFoundError),
        ("zone_id", ZoneNotFoundError),
    ],
)
def test_missing_relations(
    parcels: ParcelService, shipment: ParcelCreate, field: str, error: type[Exception]
) -> None:
    with pytest.raises(error):
        parcels.create(shipment.model_copy(update={field: 999999}))
    assert not parcels.get_all()


def test_shared_recipient_and_combined_filters(
    db: Session, parcels: ParcelService, shipment: ParcelCreate, driver: Driver
) -> None:
    assert shipment.recipient_id is not None
    other = get_sender_service(db).create(
        SenderCreate(first_name="Test", last_name="S", phone="1", address="A")
    )
    a = parcels.create(shipment)
    b = parcels.create(shipment.model_copy(update={"sender_id": other.id}))
    parcels.update(b.id, ParcelPatch(weight_kg=Decimal("2.1"), priority=Priority.HIGH))
    target = parcels.assign_driver(b.id, driver.id)
    assert parcels.get_by_recipient(shipment.recipient_id) == [target, a]
    assert parcels.get_by_sender(other.id) == [target]
    assert parcels.get_by_driver(driver.id) == [target]
    assert parcels.get_by_status(ParcelStatus.CREATED, limit=1) == [target]
    assert parcels.get_by_zone(shipment.zone_id, offset=1) == [a]
    assert parcels.get_all(sort="weight_kg", direction="asc", offset=1) == [target]
    assert parcels.get_all(
        q="liv",
        sender_id=other.id,
        recipient_id=shipment.recipient_id,
        driver_id=driver.id,
        zone_id=shipment.zone_id,
        destination_city="Safi",
        priority="high",
        status="created",
    ) == [target]
    assert parcels.get_all(priority="low") == []


def test_history_failure_after_flush_reverts_insert(
    db: Session, parcels: ParcelService, shipment: ParcelCreate
) -> None:
    db.commit()
    repo = parcels.history.repository
    with (
        patch.object(repo, "create", side_effect=RuntimeError("test")),
        pytest.raises(RuntimeError),
    ):
        parcels.create(shipment)
    assert parcels.get_all(include_archived=True) == []
    assert parcels.history.get_all() == []


@pytest.mark.parametrize("failure", ["history", "notification"])
def test_atomic_transition_rollback(
    parcels: ParcelService, shipment: ParcelCreate, driver: Driver, failure: str
) -> None:
    key = parcels.create(shipment).id
    before = parcels.assign_driver(key, driver.id)
    repo = parcels.history.repository if failure == "history" else parcels.notifications
    with (
        patch.object(repo, "create", side_effect=RuntimeError("test")),
        pytest.raises(RuntimeError),
    ):
        parcels.change_status(key, "collected")
    assert parcels.get_by_id(key) == before
    assert len(parcels.history.get_by_parcel_id(key)) == 1
    assert parcels.notifications.count_by_parcel_id(key) == 0


def test_real_history_constraint_rolls_back_and_session_recovers(
    parcels: ParcelService, shipment: ParcelCreate, driver: Driver
) -> None:
    key = parcels.create(shipment).id
    before = parcels.assign_driver(key, driver.id)
    repo = parcels.history.repository
    insert = repo.create

    def invalid_step(event: StatusHistory) -> StatusHistory:
        # PostgreSQL refuse cette transition sans livreur après l'UPDATE.
        event.driver_id = None
        return insert(event)

    with (
        patch.object(repo, "create", invalid_step),
        pytest.raises(BusinessValidationError) as error,
    ):
        parcels.change_status(key, "collected")
    assert "ck_status_history_step" not in str(error.value)
    assert parcels.get_by_id(key) == before
    assert len(parcels.history.get_by_parcel_id(key)) == 1
    assert parcels.change_status(key, "collected").status == "collected"
