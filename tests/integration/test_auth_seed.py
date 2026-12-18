"""Vrais JWT et services sur PostgreSQL. Aucune substitution de dépendance FastAPI."""

from collections import Counter, defaultdict
from collections.abc import AsyncIterator, Iterator
from itertools import pairwise
from logging import getLogger
from secrets import token_hex
from typing import Any

import httpx
import jwt
import pytest
from sqlalchemy import Connection, Engine, delete, insert, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import database
from app.core.config import get_jwt_settings
from app.core.dependencies import get_auth_service
from app.core.errors import UserAlreadyExistsError
from app.core.identity import Role
from app.core.models import (
    Driver,
    Notification,
    Parcel,
    Recipient,
    Sender,
    StatusHistory,
    User,
    Zone,
)
from app.features.auth.schema import UserCreate
from app.features.parcels.policy import ParcelStatus, Priority
from app.main import app
from app.seeds.seed import ACCOUNTS, ZONES, SeedSettings, seed


@pytest.fixture(scope="module")
def demo(engine: Engine, settings: SeedSettings) -> Iterator[Connection]:
    # La fixture engine valide le nom de la base et sa terminaison _test.
    with engine.connect() as connection, connection.begin() as outer:
        try:
            assert seed(connection, settings)
            yield connection
        finally:
            outer.rollback()


@pytest.fixture
def conn(demo: Connection) -> Iterator[Connection]:
    savepoint = demo.begin_nested()
    try:
        yield demo
    finally:
        savepoint.rollback()


@pytest.fixture
async def http(
    conn: Connection, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[httpx.AsyncClient]:
    # Seule la connexion SQL change. get_db ouvre une vraie session par requête,
    # avec son propre point de sauvegarde dans la transaction de test.
    assert not app.dependency_overrides
    monkeypatch.setattr(database, "get_engine", lambda: conn)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
    ) as client:
        yield client


def credentials(settings: SeedSettings, name: str) -> dict[str, str]:
    email = f"{name}@youlogix.test"
    role, _ = ACCOUNTS[email]
    return {"email": email, "password": settings.password(role).get_secret_value()}


async def login(
    http: httpx.AsyncClient, settings: SeedSettings, name: str
) -> dict[str, Any]:
    response = await http.post("auth/login", json=credentials(settings, name))
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    data: dict[str, Any] = response.json()
    assert data["token_type"] == "bearer" and data["expires_in"] == 3600
    assert set(data["user"]) == {"id", "email", "role", "profile_id"}
    http.headers["Authorization"] = "Bearer " + data["access_token"]
    assert (await http.get("auth/me")).json() == data["user"]
    return data


def test_seed_contents_and_idempotence(
    conn: Connection, settings: SeedSettings
) -> None:
    tables = (
        Zone,
        Sender,
        Recipient,
        Driver,
        Parcel,
        StatusHistory,
        Notification,
        User,
    )

    def snapshot() -> list[list[Any]]:
        return [
            list(conn.execute(select(model).order_by(model.id))) for model in tables
        ]

    rows = snapshot()
    assert list(map(len, rows)) == [10, 20, 30, 10, 100, 300, 200, 8]
    assert not seed(conn, settings)
    assert rows == snapshot()
    zones, senders, recipients, drivers, parcels, events, notices, users = rows
    assert {(z.name, z.postal_code) for z in zones} == set(ZONES)
    cities = {z.id: z.name for z in zones}
    destinations = {r.id: r.address for r in recipients}
    assert {d.zone_id for d in drivers} == set(cities)
    assert len({d.vehicle for d in drivers}) > 1
    assert Counter(p.status for p in parcels) == {step: 20 for step in ParcelStatus}
    assert {p.priority for p in parcels} == set(Priority)
    assert sum(p.driver_id is None for p in parcels) == 10
    assert {p.sender_id for p in parcels} == {s.id for s in senders}
    assert {p.recipient_id for p in parcels} == set(destinations)
    assert {u.email for u in users} == ACCOUNTS.keys()
    assert all(u.password_hash.startswith("$argon2id$") for u in users)
    assert sum(n.read_at is not None for n in notices) == 100
    history: dict[int, list[Any]] = defaultdict(list)
    for event in events:
        history[event.parcel_id].append(event)
    messages = {n.history_id: n for n in notices}
    driver_zones = {d.id: d.zone_id for d in drivers}
    steps = list(ParcelStatus)
    for p in parcels:
        assert p.destination_city == cities[p.zone_id]
        assert destinations[p.recipient_id].endswith(p.destination_city)
        if p.driver_id:
            assert driver_zones[p.driver_id] == p.zone_id
        journal = history[p.id]
        assert [e.new_status for e in journal] == steps[: steps.index(p.status) + 1]
        assert journal[0].driver_id is None and journal[0].old_status is None
        assert p.created_at <= journal[0].changed_at
        assert journal[0].id not in messages
        for before, after in pairwise(journal):
            assert after.old_status == before.new_status
            assert after.driver_id == p.driver_id
            n = messages[after.id]
            assert n.sender_id == p.sender_id and n.parcel_id == p.id
            assert before.changed_at <= after.changed_at <= n.created_at
            assert n.read_at is None or n.read_at >= n.created_at


def test_role_profile_and_email_constraints(conn: Connection) -> None:
    user = conn.execute(select(User).where(User.role == Role.SENDER)).first()
    assert user is not None
    for changes in (
        {"role": Role.SENDER},
        {"role": Role.MANAGER, "sender_id": user.sender_id},
        {"role": Role.SENDER, "sender_id": user.sender_id},
        {"role": Role.MANAGER, "email": user.email},
        {"role": Role.MANAGER, "email": "CASE@youlogix.test"},
        {"role": Role.DRIVER, "driver_id": -1},
    ):
        with pytest.raises(IntegrityError), conn.begin_nested():
            conn.execute(
                insert(User).values(
                    {
                        "email": "new@youlogix.test",
                        "password_hash": user.password_hash,
                        **changes,
                    }
                )
            )


def test_internal_creation_and_normalized_duplicates(
    conn: Connection, settings: SeedSettings
) -> None:
    with Session(bind=conn, join_transaction_mode="create_savepoint") as session:
        service = get_auth_service(session)
        data = UserCreate(
            email="  OPS@YouLogiX.test ",
            role=Role.MANAGER,
            password=settings.seed_manager_password,
        )
        user = service.create_user(data)
        assert user.email == "ops@youlogix.test"
        assert service.users.exists_by_email("OPS@youlogix.test")
        with pytest.raises(UserAlreadyExistsError):
            service.create_user(data)


@pytest.mark.anyio
async def test_login_and_account_state(
    http: httpx.AsyncClient, settings: SeedSettings, conn: Connection
) -> None:
    body = credentials(settings, "manager")
    ok = await http.post(
        "auth/login", json={**body, "email": " MANAGER@YouLogiX.test "}
    )
    assert ok.status_code == 200 and ok.json()["user"]["email"] == body["email"]
    assert (
        await http.post("auth/login", json={**body, "role": "manager"})
    ).status_code == 422
    data = await login(http, settings, "manager")
    user_id = data["user"]["id"]
    assert user_id == data["user"]["profile_id"]
    assert (await http.get("zones")).status_code == 200
    bad_password = await http.post(
        "auth/login", json={**body, "password": token_hex(16)}
    )
    assert bad_password.status_code == 401
    assert bad_password.json()["code"] == "INVALID_CREDENTIALS"
    conn.execute(update(User).where(User.id == user_id).values(is_active=False))
    assert (await http.get("auth/me")).status_code == 401
    for attempt in (
        body,
        {**body, "email": "unknown@youlogix.test"},
    ):
        failed = await http.post("auth/login", json=attempt)
        assert (
            failed.status_code == 401 and failed.headers["WWW-Authenticate"] == "Bearer"
        )
        assert failed.json()["code"] == "INVALID_CREDENTIALS"
        assert (
            body["password"] not in failed.text and "password_hash" not in failed.text
        )
    conn.execute(delete(User).where(User.id == user_id))
    assert (await http.get("auth/me")).status_code == 401


@pytest.mark.anyio
async def test_authentication_logs(
    http: httpx.AsyncClient, settings: SeedSettings, caplog: pytest.LogCaptureFixture
) -> None:
    logger = getLogger("app")
    logger.addHandler(caplog.handler)
    try:
        result = await login(http, settings, "driver")
        assert (await http.get("senders")).status_code == 403
    finally:
        logger.removeHandler(caplog.handler)
    assert "status=403" in caplog.text
    assert result["access_token"] not in caplog.text
    assert settings.seed_driver_password.get_secret_value() not in caplog.text
    assert "password_hash" not in caplog.text


@pytest.mark.anyio
async def test_password_revokes_all_tokens(
    http: httpx.AsyncClient, settings: SeedSettings
) -> None:
    old = credentials(settings, "sender")
    tokens = [(await login(http, settings, "sender"))["access_token"] for _ in range(2)]
    new = token_hex(18)
    assert (
        await http.patch(
            "auth/password", json={"current_password": new, "new_password": new}
        )
    ).status_code == 422
    response = await http.patch(
        "auth/password", json={"current_password": old["password"], "new_password": new}
    )
    assert response.status_code == 204 and not response.content
    for token in tokens:
        assert (
            await http.get("auth/me", headers={"Authorization": "Bearer " + token})
        ).status_code == 401
    assert (await http.post("auth/login", json=old)).status_code == 401
    assert (
        await http.post("auth/login", json={**old, "password": new})
    ).status_code == 200


@pytest.mark.anyio
async def test_token_validation_and_database_role(
    http: httpx.AsyncClient, settings: SeedSettings, conn: Connection
) -> None:
    key = get_jwt_settings().secret_key.get_secret_value()
    login_data = await login(http, settings, "sender")
    claims = jwt.decode(login_data["access_token"], key, algorithms=["HS256"])
    assert set(claims) == {"iat", "exp", "sub", "role", "jti", "ver"}
    invalid = [
        "malformed",
        jwt.encode(claims, token_hex(32)),
        jwt.encode(claims, key, algorithm="HS384"),
        jwt.encode({**claims, "iat": 1, "exp": 2}, key),
        *[
            jwt.encode({**claims, "sub": sub}, key)
            for sub in ("0", "-1", " 1", "01", str(2**63))
        ],
        *[
            jwt.encode({k: v for k, v in claims.items() if k != omit}, key)
            for omit in claims
        ],
    ]
    for token in invalid:
        result = await http.get("auth/me", headers={"Authorization": "Bearer " + token})
        assert (
            result.status_code == 401 and result.headers["WWW-Authenticate"] == "Bearer"
        )
        assert token not in result.text
    # Même une ancienne revendication de rôle signée ne donne aucun droit supplémentaire.
    http.headers["Authorization"] = "Bearer " + jwt.encode(
        {**claims, "role": "manager", "profile_id": 1}, key
    )
    assert (await http.get("zones")).status_code == 403
    assert (await http.get("auth/me")).json() == login_data["user"]
    conn.execute(
        update(User)
        .where(User.id == int(claims["sub"]))
        .values(role=Role.MANAGER, sender_id=None)
    )
    assert (await http.get("zones")).status_code == 200


@pytest.mark.anyio
@pytest.mark.parametrize("name", ["sender", "recipient", "driver"])
async def test_scoped_jwt_access(
    http: httpx.AsyncClient, settings: SeedSettings, name: str
) -> None:
    other = (await login(http, settings, name + "2"))["user"]
    other_parcels = (await http.get("parcels?status=created")).json()["items"]
    foreign_id = other_parcels[0]["id"]
    current = (await login(http, settings, name))["user"]
    field = name + "_id"
    page = (await http.get("parcels?size=100")).json()
    assert len(page["items"]) == page["total"] > 0
    assert {p[field] for p in page["items"]} == {current["profile_id"]}
    assert {p["status"] for p in page["items"]} == set(ParcelStatus)
    for query in (f"{field}={other['profile_id']}", f"parcel_id={foreign_id}"):
        empty = (await http.get("parcels?" + query)).json()
        assert not empty["items"] and empty["total"] == 0
    assert (await http.get("recipients")).status_code == 403
    assert (await http.get(f"parcels/{foreign_id}/history")).status_code == 403
    own_id = next(p["id"] for p in page["items"] if p["status"] == "created")
    if name == "driver":
        step = {"status": "collected"}
        assert (
            await http.patch(f"parcels/{foreign_id}/status", json=step)
        ).status_code == 404
        assert (
            await http.patch(f"parcels/{own_id}/status", json=step)
        ).status_code == 200
    else:
        assert (await http.get(f"parcels/{foreign_id}/tracking")).status_code == 404
        assert (await http.get(f"parcels/{own_id}/tracking")).status_code == 200


@pytest.mark.anyio
async def test_shared_delivery_and_private_notifications(
    http: httpx.AsyncClient, settings: SeedSettings
) -> None:
    await login(http, settings, "manager")
    assert (await http.get("parcels")).json()["total"] == 100
    await login(http, settings, "sender")
    parcel = (await http.get("parcels?status=delivered")).json()["items"][0]
    route = f"parcels/{parcel['id']}"
    unread = (await http.get("notifications?unread=true")).json()
    assert unread["total"] == 5
    item = unread["items"][0]
    mark = f"notifications/{item['id']}/read"
    await login(http, settings, "sender2")
    assert item not in (await http.get("notifications")).json()["items"]
    assert (await http.patch(mark)).status_code == 404
    await login(http, settings, "sender")
    assert (await http.patch(mark)).json()["read_at"]
    for name in ("driver", "recipient"):
        profile = (await login(http, settings, name))["user"]["profile_id"]
        assert profile == parcel[name + "_id"]
        assert (await http.get("notifications")).status_code == 403
    assert (await http.get(f"{route}/tracking")).status_code == 200
    await login(http, settings, "manager")
    assert len((await http.get(f"{route}/history")).json()["items"]) == 5
