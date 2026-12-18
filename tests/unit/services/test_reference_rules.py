from unittest.mock import Mock

import pytest
from psycopg.errors import UniqueViolation
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import (
    AlreadyExistsError,
    DriverNotFoundError,
    RecipientNotFoundError,
    ResourceInUseError,
    SenderNotFoundError,
    ZoneNotFoundError,
)
from app.core.models import Driver, Recipient, Sender, Zone
from app.features.drivers.repository import DriverRepository
from app.features.drivers.service import DriverService
from app.features.recipients.repository import RecipientRepository
from app.features.recipients.schema import RecipientPatch
from app.features.recipients.service import RecipientService
from app.features.senders.repository import SenderRepository
from app.features.senders.schema import SenderPatch
from app.features.senders.service import SenderService
from app.features.tracking.repository import StatusHistoryRepository
from app.features.zones.repository import ZoneRepository
from app.features.zones.schema import ZoneCreate, ZonePatch
from app.features.zones.service import ZoneService
from app.shared.transaction import transaction


def test_zone_partial_conflict_and_same_record() -> None:
    repo = Mock(spec=ZoneRepository, session=Mock(spec=Session))
    zone = Zone(id=1, name="Port", postal_code="0001")
    repo.lock_by_id.return_value = zone
    repo.get_by_name_and_postal_code.return_value = Zone(id=2)
    service = ZoneService(repo)
    with pytest.raises(AlreadyExistsError):
        service.update(1, ZonePatch(name=" Centre "))
    repo.get_by_name_and_postal_code.assert_called_once_with("Centre", "0001")
    repo.update.assert_not_called()
    repo.session.rollback.assert_called_once()

    repo.get_by_name_and_postal_code.return_value = zone
    repo.update.return_value = zone
    assert service.update(1, ZonePatch(postal_code="0001")).id == 1
    repo.update.assert_called_once_with(zone, {"postal_code": "0001"})
    repo.session.commit.assert_called_once()


def test_unique_race_at_commit() -> None:
    repo = Mock(spec=ZoneRepository, session=Mock(spec=Session))
    repo.get_by_name_and_postal_code.return_value = None
    repo.create.return_value = Zone(id=1, name="Port", postal_code="1")
    error = UniqueViolation("paramètres SQL privés")
    repo.session.commit.side_effect = IntegrityError("INSERT", {}, error)
    with pytest.raises(AlreadyExistsError) as exc:
        ZoneService(repo).create(ZoneCreate(name="Port", postal_code="1"))
    assert "SQL" not in str(exc.value)
    repo.session.rollback.assert_called_once()


def test_unexpected_integrity_failure_is_not_hidden() -> None:
    db = Mock(spec=Session)
    error = IntegrityError(None, None, Exception("unexpected"))
    with pytest.raises(IntegrityError) as exc, transaction(db):
        raise error
    assert exc.value is error
    db.rollback.assert_called_once()


def test_sender_and_recipient_are_not_unique_contacts() -> None:
    db = Mock(spec=Session)
    senders = Mock(spec=SenderRepository, session=db)
    recipients = Mock(spec=RecipientRepository, session=db)
    data = {"first_name": "A", "last_name": "B", "address": "Safi", "phone": "1"}
    senders.get_by_email.return_value = [Sender(id=i, **data) for i in (1, 2)]
    recipients.get_by_phone.return_value = [Recipient(id=i, **data) for i in (3, 4)]
    assert len(SenderService(senders).get_by_email(None, limit=2)) == 2
    assert len(RecipientService(recipients).get_by_phone("1", offset=1)) == 2
    senders.get_by_email.assert_called_once_with(None, limit=2)
    recipients.get_by_phone.assert_called_once_with("1", offset=1)


def test_missing_references() -> None:
    db = Mock(spec=Session)
    repo = Mock(session=db)
    repo.get_by_id.return_value = None
    with pytest.raises(ZoneNotFoundError):
        ZoneService(repo).get_by_id(1)
    with pytest.raises(SenderNotFoundError):
        SenderService(repo).get_by_id(1)
    with pytest.raises(RecipientNotFoundError):
        RecipientService(repo).get_by_id(1)
    with pytest.raises(DriverNotFoundError):
        DriverService(repo, repo, repo).get_by_id(1)


def test_driver_history_alone_blocks_deletion() -> None:
    db = Mock(spec=Session)
    drivers = Mock(spec=DriverRepository, session=db)
    history = Mock(spec=StatusHistoryRepository, session=db)
    drivers.lock_by_id.return_value = Driver(id=7, zone_id=1)
    drivers.has_assigned_parcels.return_value = False
    history.count_by_driver_id.return_value = 1
    service = DriverService(drivers, Mock(session=db), history)
    with pytest.raises(ResourceInUseError):
        service.delete(7)
    drivers.delete.assert_not_called()
    db.commit.assert_not_called()


def test_partial_input_distinguishes_null_and_omitted_fields() -> None:
    assert SenderPatch(email=None).model_dump(exclude_unset=True) == {"email": None}
    with pytest.raises(ValidationError):
        RecipientPatch(phone=None)
    with pytest.raises(ValidationError):
        SenderPatch()
    with pytest.raises(ValidationError):
        ZonePatch(postal_code="   ")
