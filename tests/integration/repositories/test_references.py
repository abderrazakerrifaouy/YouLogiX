from typing import TypeVar

import pytest
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.models import Driver, Parcel, Zone
from app.features.drivers.repository import DriverRepository
from app.features.parcels.repository import ParcelRepository
from app.features.recipients.repository import RecipientRepository
from app.features.senders.repository import SenderRepository
from app.features.zones.repository import ZoneRepository

ContactRepo = TypeVar("ContactRepo", SenderRepository, RecipientRepository)


def test_zone_crud(db: Session, zone: Zone) -> None:
    zones = ZoneRepository(db)
    key = zone.id
    assert zones.get_by_id(key) is zone
    assert zones.exists(key)
    assert zones.count() == 1
    assert zones.update(zone, {"name": "Port"}) is zone
    db.expire_all()
    assert zones.get_by_name_and_postal_code("Port", "00123") is zone
    assert zone.name == "Port"
    assert zones.exists_by_name_and_postal_code("Port", "00123")
    assert not zones.exists_by_name_and_postal_code("Centre", "00123")
    zones.delete(zone)
    assert zones.get_by_id(key) is None
    assert not zones.exists(key)
    assert zones.get_by_name_and_postal_code("Port", "00123") is None
    assert zones.get_all() == []


def test_zone_composite_uniqueness(db: Session, zone: Zone) -> None:
    zones = ZoneRepository(db)
    other = zones.create(Zone(name=zone.name, postal_code="321"))
    third = zones.create(Zone(name="Port", postal_code=zone.postal_code))
    assert zones.get_by_name(zone.name) == [other, zone]
    assert zones.get_by_postal_code("00123") == [third, zone]
    assert zones.count(name=zone.name) == 2
    assert zones.get_all(sort="name", direction="asc") == [zone, other, third]
    with pytest.raises(IntegrityError):
        zones.create(Zone(name=zone.name, postal_code=zone.postal_code))


@pytest.mark.parametrize("field", ["id", "_sa_instance_state", "unknown"])
def test_reject_entire_invalid_update(
    db: Session, zone: Zone, field: str
) -> None:
    zones = ZoneRepository(db)
    with pytest.raises(ValueError):
        zones.update(zone, {"name": "Changed", field: 42})
    assert zone.name == "Centre"
    assert not db.is_modified(zone)


def test_reject_previously_modified_key(db: Session, zone: Zone) -> None:
    zone.id += 1
    with pytest.raises(ValueError):
        ZoneRepository(db).update(zone, {"name": "Port"})


def test_foreign_key_restricts_delete(
    db: Session, zone: Zone, driver: Driver
) -> None:
    zones = ZoneRepository(db)
    assert zones.has_assigned_drivers(zone.id)
    assert not zones.has_related_parcels(zone.id)
    with pytest.raises(IntegrityError):
        zones.delete(zone)


@pytest.mark.parametrize("repository", [SenderRepository, RecipientRepository])
def test_contact_lookups_and_literal_search(
    db: Session, repository: type[ContactRepo]
) -> None:
    contacts = repository(db)
    records = [
        contacts.create(
            contacts.model(
                first_name=name,
                last_name="Same",
                email=email,
                phone="0101",
                address="Test",
            )
        )
        for name, email in (
            ("Alpha", "shared@example.org"),
            ("Beta", "shared@example.org"),
            ("A%_/B", None),
        )
    ]
    first, second, third = records
    assert contacts.get_by_email("shared@example.org") == [second, first]
    assert contacts.get_by_email(None) == [third]
    assert contacts.get_by_phone("0101", limit=1, offset=1) == [second]
    assert contacts.get_by_phone("missing") == []
    assert contacts.search("aLpHa") == [first]
    assert contacts.search("%_/") == [third]
    assert contacts.search("@EXAMPLE") == [second, first]
    assert contacts.search("01") == records[::-1]
    assert contacts.count(q="sam") == 3
    assert contacts.search("sam", sort="last_name", direction="asc") == records
    assert not contacts.has_related_parcels(first.id)
    contacts.update(first, {"email": None})
    assert contacts.count(email=None) == 2
    contacts.delete(first)
    assert contacts.count() == 2


def test_driver_queries_and_active_assignments(
    db: Session, zone: Zone, driver: Driver, parcel: Parcel
) -> None:
    drivers = DriverRepository(db)
    other_zone = ZoneRepository(db).create(Zone(name="Port", postal_code="2"))
    second = drivers.create(
        Driver(
            first_name="Other",
            last_name="Driver",
            vehicle="Van",
            phone=driver.phone,
            zone_id=other_zone.id,
        )
    )
    assert drivers.get_by_phone(driver.phone) == [second, driver]
    assert drivers.search("vAn", zone_id=zone.id) == [driver]
    assert drivers.search("other") == [second]
    assert drivers.get_all(vehicle="Van", limit=1) == [second]
    assert drivers.count(q="van", zone_id=zone.id) == 1
    assert drivers.get_by_zone_id(zone.id) == [driver]
    assert drivers.count_by_zone_id(zone.id) == 1
    assert not drivers.has_assigned_parcels(driver.id)
    assert not drivers.has_active_parcels(driver.id)

    parcels = ParcelRepository(db)
    parcels.update(parcel, {"driver_id": driver.id})
    assert drivers.has_assigned_parcels(driver.id)
    assert drivers.has_active_parcels(driver.id)
    parcels.update(parcel, {"status": "delivered"})
    assert drivers.has_assigned_parcels(driver.id)
    assert not drivers.has_active_parcels(driver.id)


def test_lock_refreshes_cached_driver(db: Session, driver: Driver) -> None:
    drivers = DriverRepository(db)
    db.execute(
        update(Driver)
        .where(Driver.id == driver.id)
        .values(vehicle="Bike")
        .execution_options(synchronize_session=False)
    )
    assert driver.vehicle == "Van"
    assert drivers.lock_by_id(driver.id) is driver
    assert driver.vehicle == "Bike"
    assert drivers.lock_by_id(-1) is None
