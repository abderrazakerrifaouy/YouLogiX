from typing import Any

import httpx
import pytest

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize("path", ["zones", "senders", "recipients", "drivers"])
async def test_reference_crud(api: httpx.AsyncClient, path: str) -> None:
    data: dict[str, Any] = {
        "last_name": "Exemple",
        "first_name": "Sara",
        "phone": "0101",
    }
    change = {"last_name": "Test"}
    if path == "zones":
        data = {"name": "Safi", "postal_code": "04600"}
        change = {"name": "Safi Port"}
    elif path == "drivers":
        zone = await api.post("zones", json={"name": "Rabat", "postal_code": "10000"})
        data.update(vehicle="Fourgon", zone_id=zone.json()["id"])
    else:
        data.update(address="5 rue Exemple, Casablanca", email="test@example.org")

    created = await api.post(path, json=data)
    assert created.status_code == 201, created.text
    item = created.json()
    url = f"{path}/{item['id']}"
    assert item == {"id": item["id"], **data}
    assert (await api.get(url)).json() == item
    filters: dict[str, dict[str, str | int | None]] = {
        "zones": {"q": "afi", "postal_code": "04600"},
        "drivers": {"zone_id": data.get("zone_id"), "vehicle": "Fourgon"},
        "senders": {"email": "test@example.org", "phone": "0101"},
        "recipients": {"q": "Exem", "phone": "0101"},
    }
    page = await api.get(path, params=filters[path])
    assert page.json() == {"page": 1, "size": 20, "total": 1, "items": [item]}
    updated = await api.patch(url, json=change)
    assert updated.status_code == 200 and updated.json() == item | change
    for payload in ({}, {"id": 42}, {next(iter(change)): None}):
        assert (await api.patch(url, json=payload)).status_code == 422
    deleted = await api.delete(url)
    assert deleted.status_code == 204 and not deleted.content
    missing = await api.get(url)
    assert missing.status_code == 404
    assert set(missing.json()) == {"code", "message", "request_id"}


async def test_pages_sort_and_final_zone_conflict(api: httpx.AsyncClient) -> None:
    ids = []
    for code in ("01", "02", "03"):
        response = await api.post("zones", json={"name": "Centre", "postal_code": code})
        ids.append(response.json()["id"])
    await api.post("zones", json={"name": "Port", "postal_code": "01"})
    for number, expected in [(1, ids[:2]), (2, ids[2:]), (3, [])]:
        result = await api.get(
            "zones",
            params={
                "name": "Centre",
                "size": 2,
                "page": number,
                "sort": "name",
                "direction": "asc",
            },
        )
        page = result.json()
        assert page["total"] == 3 and page["page"] == number and page["size"] == 2
        assert [row["id"] for row in page["items"]] == expected
    response = await api.patch(f"zones/{ids[1]}", json={"postal_code": "01"})
    assert response.status_code == 409 and response.json()["code"] == "ALREADY_EXISTS"
    assert (await api.get(f"zones/{ids[1]}")).json()["postal_code"] == "02"


@pytest.mark.parametrize(
    "path",
    [
        "zones/0",
        "zones/-1",
        "zones/abc",
        "drivers/9223372036854775808",
        "senders?page=0",
        "recipients?size=101",
        "drivers?size=0",
        "zones?direction=back",
        "zones?sort=postal_code",
        "drivers?zone_id=0",
        "parcels?status=unknown",
        "parcels?priority=urgent",
        "parcels?q=%20",
        "parcels?include_archived=true",
        "parcels?offset=-1",
        "parcels?page=9223372036854775807&size=20",
    ],
)
async def test_query_and_path_validation(api: httpx.AsyncClient, path: str) -> None:
    response = await api.get(path)
    assert response.status_code == 422, response.text
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["request_id"] == response.headers["X-Request-ID"]
