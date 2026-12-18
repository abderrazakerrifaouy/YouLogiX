import pytest
from sqlalchemy.orm import Session

from app.core.dependencies import (
    get_driver_service,
    get_recipient_service,
    get_sender_service,
    get_zone_service,
)
from app.core.errors import (
    AlreadyExistsError,
    DriverNotFoundError,
    RecipientNotFoundError,
    ResourceInUseError,
    SenderNotFoundError,
    ZoneNotFoundError,
)
from app.features.drivers.schema import DriverCreate, DriverPatch
from app.features.recipients.schema import RecipientCreate, RecipientPatch
from app.features.senders.schema import SenderCreate, SenderPatch
from app.features.zones.schema import ZoneCreate, ZonePatch


def test_zone_uniqueness_on_final_values(db: Session) -> None:
    service = get_zone_service(db)
    first = service.create(ZoneCreate(name="Centre", postal_code="001"))
    other = service.create(ZoneCreate(name="Port", postal_code="001"))
    third = service.create(ZoneCreate(name="Centre", postal_code="002"))
    assert service.get_by_postal_code("001", sort="name", direction="asc") == [
        first,
        other,
    ]
    assert service.get_all(q="CENT", limit=1, offset=1) == [first]
    assert service.update(first.id, ZonePatch(name="Centre")) == first
    with pytest.raises(AlreadyExistsError):
        service.create(ZoneCreate(name=" Centre ", postal_code="001"))
    with pytest.raises(AlreadyExistsError):
        service.update(other.id, ZonePatch(name="Centre"))
    with pytest.raises(AlreadyExistsError):
        service.update(third.id, ZonePatch(postal_code="001"))
    assert service.update(third.id, ZonePatch(name="Sud")).postal_code == "002"
    service.delete(third.id)
    with pytest.raises(ZoneNotFoundError):
        service.get_by_id(third.id)


def test_shared_contact_details_and_null_email(db: Session) -> None:
    senders = get_sender_service(db)
    recipients = get_recipient_service(db)
    fields = {
        "first_name": "Test",
        "last_name": "Nom",
        "address": "Adresse",
        "phone": "0123",
        "email": "test@example.org",
    }
    first = senders.create(SenderCreate(**fields))
    other = senders.create(SenderCreate(**fields))
    assert senders.get_by_email(fields["email"]) == [other, first]
    assert senders.update(other.id, SenderPatch(email=None)).email is None
    assert senders.get_by_email(None)[0].phone == "0123"
    assert senders.get_all(q="nom", sort="last_name", direction="asc", limit=1) == [
        first
    ]
    recipient = recipients.create(RecipientCreate(**fields))
    second = recipients.create(RecipientCreate(**fields))
    assert recipients.get_by_phone("0123") == [second, recipient]
    assert recipients.update(second.id, RecipientPatch(address="B")).address == "B"
    assert recipients.get_all(phone="0123", offset=1) == [recipient]
    recipients.delete(recipient.id)
    senders.delete(first.id)
    with pytest.raises(RecipientNotFoundError):
        recipients.get_by_id(recipient.id)
    with pytest.raises(SenderNotFoundError):
        senders.get_by_id(first.id)


def test_driver_zone_assignment(db: Session) -> None:
    drivers, zones = get_driver_service(db), get_zone_service(db)
    first = zones.create(ZoneCreate(name="A", postal_code="1"))
    other = zones.create(ZoneCreate(name="B", postal_code="2"))
    data = DriverCreate(
        first_name="Test",
        last_name="Livreur",
        phone="01",
        vehicle="Van",
        zone_id=first.id,
    )
    driver = drivers.create(data)
    with pytest.raises(ResourceInUseError):
        zones.delete(first.id)
    with pytest.raises(ZoneNotFoundError):
        drivers.assign_zone(driver.id, 999999)
    assert drivers.assign_zone(driver.id, other.id).zone_id == other.id
    assert drivers.get_by_zone(first.id) == []
    assert drivers.update(driver.id, DriverPatch(vehicle="Vélo")).zone_id == other.id
    assert drivers.get_all(zone_id=other.id, q="lo")[0].id == driver.id
    drivers.delete(driver.id)
    with pytest.raises(DriverNotFoundError):
        drivers.get_by_id(driver.id)
