"""Inscription HTTP avec les vraies contraintes d'unicité de PostgreSQL."""

import asyncio
from secrets import token_hex
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import Engine, delete, insert, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_sender_service
from app.core.models import Sender, User
from app.features.auth.repository import UserRepository
from app.main import app
from app.shared.pagination import ContactParams

pytestmark = pytest.mark.anyio


@pytest.fixture
def registration() -> dict[str, str]:
    return {
        "email": f"{uuid4().hex}@youlogix.test",
        "first_name": " Ines ",
        "last_name": "Exemple",
        "phone": "0102",
        "address": "Safi",
        "password": f" {token_hex(16)} ",
    }


@pytest.fixture
def visitor(
    client: httpx.AsyncClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> httpx.AsyncClient:
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    return client


async def test_register_login_me_and_no_existing_link(
    visitor: httpx.AsyncClient, db: Session, registration: dict[str, str]
) -> None:
    email = registration["email"]
    existing = db.scalar(
        insert(Sender)
        .values(
            first_name="Autre",
            last_name="Contact",
            address="Rabat",
            phone="0",
            email=email,
        )
        .returning(Sender.id)
    )
    db.commit()
    result = await visitor.post(
        "auth/register", json={**registration, "email": email.upper()}
    )
    assert result.status_code == 201
    user = result.json()
    assert set(user) == {"id", "email", "role", "profile_id"}
    assert user["email"] == email and user["role"] == "sender"
    assert user["profile_id"] != existing
    sender = db.get(Sender, user["profile_id"])
    assert sender and sender.first_name == "Ines" and sender.email == email
    contacts = get_sender_service(db).get_page(ContactParams(email=email))
    assert {record.id for record in contacts.items} == {existing, sender.id}
    account = db.get(User, user["id"])
    assert account is not None and account.sender_id == sender.id
    credentials = {key: registration[key] for key in ("email", "password")}
    login = await visitor.post("auth/login", json=credentials)
    assert login.status_code == 200 and login.json()["user"] == user
    headers = {"Authorization": "Bearer " + login.json()["access_token"]}
    assert (await visitor.get("auth/me", headers=headers)).json() == user
    duplicate = await visitor.post("auth/register", json=registration)
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "USER_ALREADY_EXISTS"
    assert len(db.scalars(select(Sender.id).where(Sender.email == email)).all()) == 2


async def test_invalid_registration(
    visitor: httpx.AsyncClient, registration: dict[str, str], db: Session
) -> None:
    for field, value in [
        ("role", "manager"),
        ("profile_id", 1),
        ("sender_id", 1),
        ("driver_id", 1),
        ("is_active", True),
        ("recipient_id", 2),
        ("unknown", 0),
        ("email", "invalid"),
        ("first_name", " "),
        ("last_name", ""),
        ("address", " "),
        ("address", "Rue\x00"),
        ("phone", "1" * 25),
        ("password", "a" * 11),
        ("password", " " * 16),
    ]:
        result = await visitor.post(
            "auth/register", json={**registration, field: value}
        )
        assert result.status_code == 422
        assert registration["password"] not in result.text
    for field in registration:
        incomplete = {k: v for k, v in registration.items() if k != field}
        assert (await visitor.post("auth/register", json=incomplete)).status_code == 422
    assert db.scalar(select(Sender.id)) is None


async def test_registration_rollback_after_user_flush(
    visitor: httpx.AsyncClient, registration: dict[str, str], db: Session
) -> None:
    create = UserRepository.create

    def fail_after_insert(repo: UserRepository, user: User) -> None:
        create(repo, user)
        raise RuntimeError("private SQL detail")

    with patch.object(
        UserRepository, "create", autospec=True, side_effect=fail_after_insert
    ) as failed:
        result = await visitor.post("auth/register", json=registration)
        failed.assert_called_once()
    assert result.status_code == 500
    assert "private SQL detail" not in result.text
    for model in (Sender, User):
        assert (
            db.scalar(select(model.id).where(model.email == registration["email"]))
            is None
        )
    assert (await visitor.post("auth/register", json=registration)).status_code == 201


async def test_concurrent_registration(
    engine: Engine,
    client: httpx.AsyncClient,
    registration: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    barrier = Barrier(2, timeout=15)
    lookup = UserRepository.exists_by_email

    def concurrent_lookup(repo: UserRepository, email: str) -> bool:
        exists = lookup(repo, email)
        barrier.wait()
        return exists

    def session():
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, session)
    monkeypatch.setattr(UserRepository, "exists_by_email", concurrent_lookup)
    email = registration["email"]
    try:
        responses = await asyncio.gather(
            client.post("auth/register", json=registration),
            client.post("auth/register", json={**registration, "email": email.upper()}),
        )
        assert sorted(r.status_code for r in responses) == [201, 409]
        with engine.connect() as conn:
            profile = conn.scalars(select(Sender.id).where(Sender.email == email)).one()
            assert (
                conn.scalars(select(User.sender_id).where(User.email == email)).one()
                == profile
            )
    finally:
        with engine.begin() as conn:
            conn.execute(delete(User).where(User.email == email))
            conn.execute(delete(Sender).where(Sender.email == email))
