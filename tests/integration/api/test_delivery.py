"""Démonstration du parcours complet, exclusivement via HTTP."""

from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.core.identity import Role
from app.features.parcels.policy import ParcelStatus

pytestmark = pytest.mark.anyio


async def create(api: httpx.AsyncClient, path: str, data: dict[str, Any]) -> int:
    response = await api.post(path, json=data)
    assert response.status_code == 201, response.text
    return int(response.json()["id"])


async def test_delivery_from_creation_to_read_receipt(
    api: httpx.AsyncClient,
    as_role: Callable[[Role, int], None],
) -> None:
    zone = await create(api, "zones", {"name": "Safi Centre", "postal_code": "46000"})
    sender = await create(
        api,
        "senders",
        {
            "first_name": "Salma",
            "last_name": "Exemple",
            "phone": "0101",
            "address": "Casablanca",
        },
    )
    recipient = await create(
        api,
        "recipients",
        {
            "first_name": "Amine",
            "last_name": "Exemple",
            "phone": "0202",
            "address": "Safi",
        },
    )
    driver = await create(
        api,
        "drivers",
        {
            "first_name": "Nour",
            "last_name": "Exemple",
            "phone": "0303",
            "vehicle": "Van",
            "zone_id": zone,
        },
    )
    data = {
        "sender_id": sender,
        "recipient_id": recipient,
        "zone_id": zone,
        "destination_city": "Safi",
        "weight_kg": 1.25,
        "description": "Deux livres",
    }
    key = await create(api, "parcels", data)
    url = f"parcels/{key}"
    details = (await api.get(url)).json()
    assert details["status"] == "created" and details["weight_kg"] == 1.25
    assert details["driver_id"] is None and "archived_at" not in details
    initial = (await api.get(f"{url}/history")).json()["items"]
    assert len(initial) == 1
    assert initial[0]["new_status"] == "created"
    assert initial[0]["old_status"] is initial[0]["driver_id"] is None
    public = f"public/colis/{key}/statut"
    assert (await api.get(public)).json() == {
        "status": "created",
        "last_updated_at": initial[0]["changed_at"],
        "destination_city": "Safi",
    }
    for change in (
        {"status": "delivered"},
        {"driver_id": driver},
        {"sender_id": sender},
        {"weight_kg": 0},
    ):
        assert (await api.patch(url, json=change)).status_code == 422
    updated = await api.patch(url, json={"priority": "high"})
    assert updated.status_code == 200
    assert updated.json() == {**details, "priority": "high"}

    assignment = f"{url}/assignment"
    for _ in range(2):
        result = await api.put(assignment, json={"driver_id": driver})
        assert result.status_code == 200
        assert (
            result.json()["driver_id"] == driver
            and result.json()["status"] == "created"
        )
    assert (await api.get(f"{url}/history")).json()["items"] == initial
    assert (await api.delete(url)).status_code == 409
    assert (await api.delete(f"drivers/{driver}")).status_code == 409
    filters: dict[str, str | int] = {
        "q": "livres",
        "parcel_id": key,
        "status": "created",
        "zone_id": zone,
        "priority": "high",
        "destination_city": "Safi",
        "sender_id": sender,
        "recipient_id": recipient,
        "driver_id": driver,
        "sort": "weight_kg",
    }
    combined = await api.get("parcels", params=filters)
    assert combined.json()["items"] == [result.json()]
    assert (await api.get("parcels", params={**filters, "priority": "low"})).json()[
        "total"
    ] == 0
    as_role(Role.SENDER, sender)
    assert (await api.get("notifications")).json()["total"] == 0

    as_role(Role.DRIVER, driver)
    status = f"{url}/status"
    assert (await api.patch(status, json={"status": "unknown"})).status_code == 422
    assert (await api.patch(status, json={"status": "in_stock"})).status_code == 409
    for target in list(ParcelStatus)[1:]:
        for _ in range(2):
            step = await api.patch(status, json={"status": target})
            assert step.status_code == 200 and step.json()["status"] == target
    assert (await api.patch(status, json={"status": "in_transit"})).status_code == 409

    as_role(Role.MANAGER, 1)
    history = (await api.get(f"{url}/history")).json()["items"]
    assert [row["new_status"] for row in history] == list(ParcelStatus)
    assert [row["old_status"] for row in history] == [None, *list(ParcelStatus)[:-1]]
    assert [row["driver_id"] for row in history] == [
        None,
        driver,
        driver,
        driver,
        driver,
    ]
    assert (await api.patch(url, json={"description": "Correction"})).status_code == 409
    assert (await api.delete(assignment)).status_code == 409
    assert (await api.get(public)).json() == {
        "status": "delivered",
        "last_updated_at": history[-1]["changed_at"],
        "destination_city": "Safi",
    }
    as_role(Role.SENDER, sender)
    tracking = await api.get(f"{url}/tracking")
    assert tracking.json() == {
        "parcel_id": key,
        "status": "delivered",
        "steps": [
            {"status": event["new_status"], "changed_at": event["changed_at"]}
            for event in history
        ],
    }

    response = await api.get(
        "notifications?unread=true&size=2&sort=created_at&direction=asc"
    )
    page = response.json()
    assert page["total"] == 4 and len(page["items"]) == 2
    note = page["items"][0]
    assert set(note) == {"id", "parcel_id", "message", "created_at", "read_at"}
    assert note["read_at"] is None and note["parcel_id"] == key
    read_url = f"notifications/{note['id']}/read"
    first = await api.patch(read_url)
    assert first.status_code == 200 and first.json()["read_at"]
    assert (await api.patch(read_url)).json() == first.json()
    assert (await api.get("notifications?unread=true")).json()["total"] == 3
    assert (await api.get("notifications?unread=false")).json()["total"] == 4
    as_role(Role.SENDER, sender + 1)
    assert (await api.get("notifications")).json()["total"] == 0
    assert (await api.patch(read_url)).status_code == 404
    assert (await api.get(f"notifications?sender_id={sender}")).status_code == 422
