from collections.abc import Callable
from unittest.mock import patch

import httpx
import pytest
from sqlalchemy.orm import Session

from app.core.dependencies import get_notification_service, get_recipient_service
from app.core.errors import NotificationNotFoundError
from app.core.identity import Role
from app.core.models import Driver, Recipient, Sender, Zone
from app.features.tracking.repository import StatusHistoryRepository

pytestmark = pytest.mark.anyio


async def test_scoped_lists_tracking_and_reassignment(
    api: httpx.AsyncClient,
    db: Session,
    as_role: Callable[[Role, int], None],
    zone: Zone,
    sender: Sender,
    recipient: Recipient,
    driver: Driver,
) -> None:
    contact = {
        "first_name": "B",
        "last_name": "Exemple",
        "phone": "04",
        "address": "Safi",
    }
    other_sender = (await api.post("senders", json=contact)).json()["id"]
    other_recipient = (await api.post("recipients", json=contact)).json()["id"]
    other_driver = (
        await api.post(
            "drivers",
            json={
                "zone_id": zone.id,
                "vehicle": "Vélo",
                "first_name": "B",
                "last_name": "Exemple",
                "phone": "05",
            },
        )
    ).json()["id"]
    shipment = {
        "destination_city": "Safi",
        "zone_id": zone.id,
        "description": "Cahier",
        "weight_kg": 1,
    }
    first = (
        await api.post(
            "parcels",
            json={**shipment, "sender_id": sender.id, "recipient_id": recipient.id},
        )
    ).json()
    second = (
        await api.post(
            "parcels",
            json={
                **shipment,
                "sender_id": other_sender,
                "recipient_id": other_recipient,
            },
        )
    ).json()
    key = first["id"]
    route = f"parcels/{key}"
    assignment = f"{route}/assignment"
    assert (await api.put(assignment, json={"driver_id": driver.id})).status_code == 200
    as_role(Role.SENDER, sender.id)
    assert (await api.get("parcels?size=1")).json()["total"] == 1
    assert (await api.get(f"parcels?sender_id={other_sender}")).json()["total"] == 0
    assert (await api.get(f"parcels?parcel_id={second['id']}")).json()["items"] == []
    assert (await api.get(f"{route}/tracking")).status_code == 200
    assert (await api.get(f"parcels/{second['id']}/tracking")).status_code == 404
    assert (await api.get(route)).status_code == 200
    assert (await api.get(f"parcels/{second['id']}")).status_code == 404
    as_role(Role.SENDER, other_sender)
    assert (await api.get(f"{route}/tracking")).status_code == 404
    as_role(Role.DRIVER, driver.id)
    assert (await api.get(route)).status_code == 200
    assert (await api.get("parcels?size=1")).json()["items"][0]["id"] == key
    assert (await api.get(f"parcels?driver_id={other_driver}")).json()["total"] == 0

    as_role(Role.MANAGER, 1)
    assert (
        await api.put(assignment, json={"driver_id": other_driver})
    ).status_code == 200
    as_role(Role.DRIVER, driver.id)
    assert (await api.get("parcels")).json()["total"] == 0
    assert (await api.get(route)).status_code == 404
    for status in ("created", "collected"):
        assert (
            await api.patch(f"{route}/status", json={"status": status})
        ).status_code == 404
    as_role(Role.DRIVER, other_driver)
    assert (
        await api.patch(f"{route}/status", json={"status": "collected"})
    ).status_code == 200
    as_role(Role.MANAGER, 1)
    assert (await api.patch(route, json={"weight_kg": 4})).status_code == 409

    as_role(Role.SENDER, sender.id)
    notification = (await api.get("notifications")).json()["items"][0]
    service = get_notification_service(db)
    visible = service.get_by_id(notification["id"], sender.id)
    assert visible.parcel_id == key and visible.read_at is None
    with pytest.raises(NotificationNotFoundError):
        service.get_by_id(notification["id"], other_sender)


async def test_sender_creation_and_transaction(
    api: httpx.AsyncClient,
    as_role: Callable[[Role, int], None],
    zone: Zone,
    sender: Sender,
    recipient: Recipient,
    db: Session,
) -> None:
    # Préserve les fixtures des rollbacks du service dans la transaction de test.
    db.commit()
    shipment = {
        "destination_city": "Rabat",
        "zone_id": zone.id,
        "description": "Cahier",
        "weight_kg": 1.5,
    }
    contact = {
        "first_name": "Ines",
        "last_name": "Exemple",
        "phone": "081",
        "address": "Rabat",
    }
    body = {**shipment, "recipient": contact}
    assert (await api.post("parcels", json=body)).status_code == 422
    as_role(Role.SENDER, sender.id)
    for invalid in (
        shipment,
        {**body, "recipient_id": recipient.id},
        {**body, "weight_kg": -1},
        {**body, "status": "created"},
    ):
        assert (await api.post("parcels", json=invalid)).status_code == 422
    for forbidden in ({"sender_id": sender.id}, {"priority": "normal"}):
        assert (
            await api.post("parcels", json={**body, **forbidden})
        ).status_code == 403
    assert (
        await api.post("parcels", json={**shipment, "recipient_id": recipient.id})
    ).status_code == 404
    before = get_recipient_service(db).get_all()
    with patch.object(
        StatusHistoryRepository,
        "create",
        side_effect=RuntimeError("private SQL detail"),
    ):
        failure = await api.post("parcels", json=body)
    assert failure.status_code == 500
    assert "private SQL detail" not in failure.text
    assert get_recipient_service(db).get_all() == before
    assert (await api.get("parcels")).json()["total"] == 0

    created = await api.post("parcels", json=body)
    assert created.status_code == 201, created.text
    item = created.json()
    assert item["sender_id"] == sender.id and item["priority"] == "normal"
    reuse = await api.post(
        "parcels", json={**shipment, "recipient_id": item["recipient_id"]}
    )
    assert reuse.status_code == 201
    assert (await api.get("parcels?size=1&page=2")).json()["total"] == 2


async def test_unassignment_archive_and_notification_lookup(
    api: httpx.AsyncClient,
    zone: Zone,
    sender: Sender,
    recipient: Recipient,
    driver: Driver,
    db: Session,
) -> None:
    created = await api.post(
        "parcels",
        json={
            "zone_id": zone.id,
            "sender_id": sender.id,
            "recipient_id": recipient.id,
            "description": "Test",
            "weight_kg": 1,
            "destination_city": "Marrakech",
        },
    )
    parcel_id = created.json()["id"]
    url = f"parcels/{parcel_id}"
    other = (await api.post("zones", json={"name": "Nord", "postal_code": "02"})).json()
    assert (
        await api.patch(f"drivers/{driver.id}", json={"zone_id": other["id"]})
    ).status_code == 200
    assignment = f"{url}/assignment"
    assert (await api.put(assignment, json={"driver_id": driver.id})).status_code == 409
    assert (await api.patch(url, json={"zone_id": other["id"]})).status_code == 200
    assert (await api.put(assignment, json={"driver_id": driver.id})).status_code == 200
    assert (
        await api.patch(f"drivers/{driver.id}", json={"zone_id": zone.id})
    ).status_code == 409
    for target in (assignment, url):
        deleted = await api.delete(target)
        assert deleted.status_code == 204 and deleted.content == b""
    assert (await api.get(url)).status_code == 404
    assert (await api.get(f"public/colis/{parcel_id}/statut")).status_code == 404
    assert (await api.get(f"{url}/tracking")).status_code == 404
    assert len((await api.get(f"{url}/history")).json()["items"]) == 1
    assert (await api.get("parcels")).json()["total"] == 0
    assert (await api.get("parcels/999999/history")).status_code == 404
    with pytest.raises(NotificationNotFoundError):
        get_notification_service(db).get_by_id(999999, sender.id)
