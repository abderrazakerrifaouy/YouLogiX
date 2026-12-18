"""Deux sessions réelles relisent la même affectation avant de changer l'état."""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import Engine, delete
from sqlalchemy.orm import Session

from app.core.dependencies import get_parcel_service
from app.core.models import (
    Driver,
    Notification,
    Parcel,
    Recipient,
    Sender,
    StatusHistory,
    Zone,
)
from app.features.parcels.schema import ParcelCreate


def test_concurrent_status_replay(engine: Engine) -> None:
    # Les deux connexions doivent voir le colis. Les données de ce seul test
    # sont donc validées puis nettoyées par leurs clés générées dans *_test.
    with Session(engine, expire_on_commit=False) as setup:
        parcels = get_parcel_service(setup)
        zone = parcels.zones.create(Zone(name=uuid4().hex, postal_code="1"))
        sender = parcels.senders.create(
            Sender(first_name="A", last_name="S", phone="1", address="A")
        )
        recipient = parcels.recipients.create(
            Recipient(first_name="B", last_name="R", phone="2", address="B")
        )
        driver = parcels.drivers.create(
            Driver(
                first_name="C", last_name="D", phone="3", vehicle="Van", zone_id=zone.id
            )
        )
        item = parcels.create(
            ParcelCreate(
                sender_id=sender.id,
                recipient_id=recipient.id,
                zone_id=zone.id,
                description="Livres",
                weight_kg=Decimal(2),
                destination_city="Safi",
            )
        )

    barrier = Barrier(2, timeout=15)

    def collect() -> str:
        with Session(engine) as db:
            service = get_parcel_service(db)
            lookup = service.drivers.lock_by_id

            def wait_for_both_reads(driver_id: int) -> Driver | None:
                barrier.wait()
                return lookup(driver_id)

            with patch.object(service.drivers, "lock_by_id", wait_for_both_reads):
                return service.change_status(item.id, "collected").status

    try:
        with Session(engine) as db:
            get_parcel_service(db).assign_driver(item.id, driver.id)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(collect) for _ in range(2)]
            assert [task.result(timeout=30) for task in results] == ["collected"] * 2
        with Session(engine) as db:
            service = get_parcel_service(db)
            assert len(service.history.get_by_parcel_id(item.id)) == 2
            assert service.notifications.count_by_parcel_id(item.id) == 1
    finally:
        with engine.begin() as conn:
            conn.execute(delete(Notification).where(Notification.parcel_id == item.id))
            conn.execute(
                delete(StatusHistory).where(StatusHistory.parcel_id == item.id)
            )
            conn.execute(delete(Parcel).where(Parcel.id == item.id))
            conn.execute(delete(Driver).where(Driver.id == driver.id))
            conn.execute(delete(Zone).where(Zone.id == zone.id))
            conn.execute(delete(Sender).where(Sender.id == sender.id))
            conn.execute(delete(Recipient).where(Recipient.id == recipient.id))
