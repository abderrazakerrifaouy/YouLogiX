from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.models import (
    Driver,
    Notification,
    Parcel,
    Sender,
    StatusHistory,
)
from app.features.notifications.repository import NotificationRepository
from app.features.parcels.repository import ParcelRepository
from app.features.senders.repository import SenderRepository
from app.features.tracking.repository import StatusHistoryRepository


@pytest.fixture
def events(
    db: Session, parcel: Parcel, driver: Driver
) -> list[StatusHistory]:
    first = datetime(2026, 1, 1, tzinfo=UTC)
    later = first + timedelta(minutes=1)
    repo = StatusHistoryRepository(db)
    return [
        repo.create(
            StatusHistory(
                parcel_id=parcel.id,
                driver_id=driver.id,
                old_status="created",
                new_status="collected",
                changed_at=later,
            )
        ),
        repo.create(
            StatusHistory(
                parcel_id=parcel.id,
                new_status="created",
                changed_at=first,
            )
        ),
        repo.create(
            StatusHistory(
                parcel_id=parcel.id,
                driver_id=driver.id,
                old_status="collected",
                new_status="in_stock",
                changed_at=later,
            )
        ),
    ]


def test_chronology_and_latest(
    db: Session, parcel: Parcel, driver: Driver, events: list[StatusHistory]
) -> None:
    repo = StatusHistoryRepository(db)
    collected, initial, stock = events
    assert repo.get_by_id(initial.id) is initial
    assert repo.get_by_parcel_id(parcel.id) == [initial, collected, stock]
    assert repo.get_latest_status(parcel.id) is stock
    assert repo.get_latest_status(-1) is None
    assert repo.get_by_driver_id(driver.id) == [collected, stock]
    assert repo.get_by_driver_id(driver.id, limit=1, offset=1) == [stock]
    assert repo.count_by_driver_id(driver.id) == 2
    assert repo.count_by_parcel_id(parcel.id) == 3
    assert repo.exists_by_parcel_and_status(parcel.id, "created")
    assert not repo.exists_by_parcel_and_status(parcel.id, "delivered")


def test_append_only_interface(
    db: Session, events: list[StatusHistory]
) -> None:
    history = StatusHistoryRepository(db)
    for repo in (history, NotificationRepository(db)):
        assert not hasattr(repo, "update")
        assert not hasattr(repo, "delete")
    with pytest.raises(ValueError):
        history.create(events[0])
    db.expunge(events[0])
    with pytest.raises(ValueError):
        history.create(events[0])


def test_duplicate_history_rejected(db: Session, parcel: Parcel) -> None:
    repo = StatusHistoryRepository(db)
    repo.create(StatusHistory(parcel_id=parcel.id, new_status="created"))
    with pytest.raises(IntegrityError):
        repo.create(StatusHistory(parcel_id=parcel.id, new_status="created"))


def make_notification(
    parcel: Parcel, event: StatusHistory, **changes: object
) -> Notification:
    values = {
        "sender_id": parcel.sender_id,
        "parcel_id": parcel.id,
        "history_id": event.id,
        "message": "Test",
    }
    return Notification(**(values | changes))


def test_notifications_and_scoped_read(
    db: Session, events: list[StatusHistory], parcel: Parcel
) -> None:
    repo = NotificationRepository(db)
    owner = parcel.sender_id
    other = SenderRepository(db).create(
        Sender(first_name="Other", last_name="Sender", phone="0", address="B")
    )
    original = datetime(2025, 1, 1, tzinfo=UTC)
    first = repo.create(make_notification(parcel, events[0], read_at=original))
    last = repo.create(make_notification(parcel, events[2]))
    assert repo.get_by_id(last.id) is last
    assert repo.get_by_id_and_sender_id(last.id, owner) is last
    assert repo.get_by_id_and_sender_id(last.id, other.id) is None
    assert repo.get_by_sender_id(owner) == [last, first]
    assert repo.get_by_sender_id(owner, sort="created_at", limit=1) == [last]
    assert repo.get_by_sender_id(owner, limit=1, offset=1) == [first]
    assert repo.get_by_sender_id(other.id) == []
    assert repo.get_by_parcel_id(parcel.id) == [last, first]
    assert repo.get_by_history_id(events[0].id) is first
    assert repo.get_by_history_id(-1) is None
    assert repo.get_unread_by_sender_id(owner) == [last]
    assert repo.count_unread_by_sender_id(owner) == 1
    assert repo.get_by_sender_id(owner, is_read=True) == [first]
    assert repo.count_by_sender_id(owner, is_read=True) == 1
    assert repo.count_by_sender_id(owner) == 2
    assert repo.mark_as_read(last.id, other.id) is None
    assert last.read_at is None
    assert repo.mark_as_read(last.id, owner) is last
    timestamp = last.read_at
    assert timestamp is not None
    assert repo.mark_as_read(last.id, owner) is last
    assert repo.mark_as_read(first.id, owner) is first
    db.expire_all()
    assert last.read_at == timestamp
    assert first.read_at == original
    assert repo.count_unread_by_sender_id(owner) == 0


@pytest.mark.parametrize("violation", ["sender", "parcel", "duplicate"])
def test_notification_constraints(
    db: Session, parcel: Parcel, events: list[StatusHistory], violation: str
) -> None:
    repo = NotificationRepository(db)
    notification = make_notification(parcel, events[0])
    if violation == "sender":
        other = SenderRepository(db).create(
            Sender(first_name="X", last_name="Y", phone="1", address="B")
        )
        notification.sender_id = other.id
    elif violation == "parcel":
        other_parcel = ParcelRepository(db).create(
            Parcel(
                sender_id=parcel.sender_id,
                recipient_id=parcel.recipient_id,
                zone_id=parcel.zone_id,
                weight_kg=parcel.weight_kg,
                destination_city="Safi",
                description="Second",
            )
        )
        notification.parcel_id = other_parcel.id
    else:
        repo.create(make_notification(parcel, events[0]))
    with pytest.raises(IntegrityError):
        repo.create(notification)


def test_shared_session_rollback(
    db: Session, parcel: Parcel, driver: Driver
) -> None:
    parcels = ParcelRepository(db)
    history = StatusHistoryRepository(db)
    notifications = NotificationRepository(db)
    key = parcel.id
    with (
        patch.object(db, "commit", side_effect=AssertionError),
        patch.object(db, "rollback", side_effect=AssertionError),
        patch.object(db, "close", side_effect=AssertionError),
    ):
        assert parcels.session is history.session is db
        assert notifications.session is db
        parcels.update(parcel, {"driver_id": driver.id, "status": "collected"})
        event = history.create(
            StatusHistory(
                parcel_id=key,
                driver_id=driver.id,
                old_status="created",
                new_status="collected",
            )
        )
        note = notifications.create(make_notification(parcel, event))
        assert notifications.mark_as_read(note.id, parcel.sender_id) is note
        assert notifications.count_by_parcel_id(key) == 1
    db.rollback()
    assert parcels.get_by_id(key, include_archived=True) is None
    assert history.count_by_parcel_id(key) == 0
    assert notifications.count_by_parcel_id(key) == 0


def test_failed_notification_reverts_transition(
    db: Session, parcel: Parcel, driver: Driver
) -> None:
    parcels = ParcelRepository(db)
    history = StatusHistoryRepository(db)
    notifications = NotificationRepository(db)
    parcels.update(parcel, {"driver_id": driver.id})
    initial = history.create(
        StatusHistory(parcel_id=parcel.id, new_status="created")
    )
    with pytest.raises(IntegrityError), db.begin_nested():
        parcels.update(parcel, {"status": "collected"})
        event = history.create(
            StatusHistory(
                parcel_id=parcel.id,
                old_status="created",
                new_status="collected",
                driver_id=driver.id,
            )
        )
        notifications.create(make_notification(parcel, event, sender_id=-1))

    assert parcel.status == "created"
    assert history.get_by_parcel_id(parcel.id) == [initial]
    assert notifications.count_by_parcel_id(parcel.id) == 0
