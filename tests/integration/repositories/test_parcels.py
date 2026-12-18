from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.models import Driver, Parcel, Recipient, Sender, StatusHistory
from app.features.drivers.repository import DriverRepository
from app.features.notifications.repository import NotificationRepository
from app.features.parcels.repository import ParcelFilters, ParcelRepository
from app.features.recipients.repository import RecipientRepository
from app.features.senders.repository import SenderRepository
from app.features.tracking.repository import StatusHistoryRepository
from app.features.zones.repository import ZoneRepository


def make_parcel(parcel: Parcel, **changes: object) -> Parcel:
    values = {
        "zone_id": parcel.zone_id,
        "sender_id": parcel.sender_id,
        "recipient_id": parcel.recipient_id,
        "description": parcel.description,
        "weight_kg": parcel.weight_kg,
        "destination_city": parcel.destination_city,
    }
    return Parcel(**(values | changes))


def test_scope_and_combined_filters(
    db: Session, parcel: Parcel, driver: Driver
) -> None:
    repo = ParcelRepository(db)
    other_sender = SenderRepository(db).create(
        Sender(first_name="S", last_name="Two", phone="1", address="A")
    )
    other_recipient = RecipientRepository(db).create(
        Recipient(first_name="R", last_name="Two", phone="2", address="B")
    )
    other = repo.create(
        make_parcel(
            parcel,
            sender_id=other_sender.id,
            recipient_id=other_recipient.id,
        )
    )
    start = datetime(2026, 1, 1, tzinfo=UTC)
    end = start + timedelta(days=1)
    target = repo.create(
        make_parcel(
            parcel,
            description="Livres 50%_/Fragile",
            created_at=start,
            priority="high",
            driver_id=driver.id,
        )
    )
    boundary = repo.create(
        make_parcel(
            target,
            created_at=end,
            priority="high",
            driver_id=driver.id,
        )
    )
    assert repo.get_by_sender_id(other_sender.id) == [other]
    assert repo.get_by_recipient_id(other_recipient.id) == [other]
    assert repo.get_by_driver_id(driver.id) == [boundary, target]
    assert repo.count_by_sender_id(parcel.sender_id) == 3
    assert repo.count_by_driver_id(driver.id) == 2
    assert repo.get_by_priority("high") == [boundary, target]
    assert repo.get_by_zone_id(parcel.zone_id, limit=1) == [boundary]
    assert repo.get_by_destination_city("Safi", offset=3) == [parcel]
    assert repo.get_by_status("created", limit=1) == [boundary]
    assert repo.count_by_status("created") == 4

    description = "50%_/fRAGILE"
    filters = ParcelFilters(
        sender_id=target.sender_id,
        recipient_id=target.recipient_id,
        driver_id=driver.id,
        zone_id=target.zone_id,
        priority="high",
        destination_city="Safi",
        status="created",
        created_from=start,
        created_to=end,
    )
    assert repo.search(description, **filters) == [target]
    assert repo.count(description, **filters) == 1
    filters["parcel_id"] = target.id
    assert repo.search(**filters) == [target]
    filters["parcel_id"] = other.id
    assert repo.get_all(**filters) == []
    assert repo.count(**filters) == 0
    assert repo.search("%") == [boundary, target]
    assert repo.search("' OR 1=1 --") == []
    assert repo.search(sender_id=other_sender.id, driver_id=driver.id) == []


def test_pagination_and_stable_sort(db: Session, parcel: Parcel) -> None:
    repo = ParcelRepository(db)
    rows = [parcel] + [repo.create(make_parcel(parcel)) for _ in range(24)]
    assert repo.get_all() == rows[::-1][:20]
    assert repo.search("livres", offset=20) == rows[::-1][20:]
    assert repo.count("livres") == 25
    assert repo.get_all(offset=25) == []
    assert repo.get_all(sort="created_at", direction="asc", limit=100) == rows
    repo.update(parcel, {"weight_kg": Decimal("7.10")})
    assert repo.get_all(sort="weight_kg", limit=2) == [parcel, rows[-1]]
    lightest = repo.get_all(sort="weight_kg", direction="asc", limit=1)
    assert lightest == rows[1:2]


@pytest.mark.parametrize(
    "options",
    [
        {"limit": 0},
        {"limit": 101},
        {"offset": -1},
        {"sort": "id desc; DROP TABLE parcels"},
        {"direction": "sideways"},
        {"unknown_field": "value"},
    ],
)
def test_reject_invalid_page_or_filter(
    db: Session, options: dict[str, Any]
) -> None:
    with pytest.raises(ValueError):
        ParcelRepository(db).search(**options)


def test_archive_preserves_history_and_references(
    db: Session, parcel: Parcel, sender: Sender
) -> None:
    repo = ParcelRepository(db)
    history = StatusHistoryRepository(db)
    event = history.create(
        StatusHistory(parcel_id=parcel.id, new_status="created")
    )
    assert repo.archive(parcel.id) is parcel
    assert parcel.archived_at is not None
    assert not hasattr(repo, "delete")
    assert repo.get_by_id(parcel.id) is None
    assert repo.archive(parcel.id) is None
    assert repo.lock_by_id(parcel.id) is None
    assert not repo.exists(parcel.id)
    assert repo.get_all() == []
    assert repo.count() == 0
    assert repo.count_by_sender_id(parcel.sender_id) == 0
    assert repo.get_by_recipient_id(parcel.recipient_id) == []
    assert repo.get_by_id(parcel.id, include_archived=True) is parcel
    assert repo.lock_by_id(parcel.id, include_archived=True) is parcel
    assert repo.exists(parcel.id, include_archived=True)
    assert repo.count(include_archived=True) == 1
    assert repo.get_by_status("created", include_archived=True) == [parcel]
    assert history.get_by_parcel_id(parcel.id) == [event]
    assert SenderRepository(db).has_related_parcels(parcel.sender_id)
    assert RecipientRepository(db).has_related_parcels(parcel.recipient_id)
    assert ZoneRepository(db).has_related_parcels(parcel.zone_id)
    with pytest.raises(IntegrityError):
        SenderRepository(db).delete(sender)


def test_foreign_key_violation_propagates(db: Session, parcel: Parcel) -> None:
    with pytest.raises(IntegrityError):
        ParcelRepository(db).create(make_parcel(parcel, driver_id=-1))


def test_restricted_fields_and_no_automatic_events(
    db: Session, parcel: Parcel, driver: Driver
) -> None:
    repo = ParcelRepository(db)
    for field in (
        "id", "sender_id", "recipient_id", "created_at", "archived_at"
    ):
        with pytest.raises(ValueError):
            repo.update(parcel, {field: None})
    repo.update(parcel, {"driver_id": driver.id, "status": "collected"})
    assert StatusHistoryRepository(db).count_by_parcel_id(parcel.id) == 0
    assert NotificationRepository(db).count_by_parcel_id(parcel.id) == 0
    with pytest.raises(IntegrityError):
        repo.archive(parcel.id)


def test_row_locks_use_for_update_and_refresh(
    db: Session, parcel: Parcel, driver: Driver
) -> None:
    repo = ParcelRepository(db)
    db.execute(
        update(Parcel)
        .where(Parcel.id == parcel.id)
        .values(description="Updated")
        .execution_options(synchronize_session=False)
    )
    with patch.object(db, "scalar", wraps=db.scalar) as scalar:
        assert DriverRepository(db).lock_by_id(driver.id) is driver
        assert repo.lock_by_id(parcel.id) is parcel
        assert scalar.call_count == 2
        assert all(
            "FOR UPDATE" in str(call.args[0]) for call in scalar.call_args_list
        )
    assert parcel.description == "Updated"
    assert repo.lock_by_id(-1) is None
