"""Fixtures communes aux repositories et services sur PostgreSQL *_test."""

import os
from collections.abc import Iterator
from decimal import Decimal
from secrets import token_hex

import pytest
from sqlalchemy import Engine, create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.identity import Role
from app.core.models import Driver, Parcel, Recipient, Sender, Zone
from app.features.drivers.repository import DriverRepository
from app.features.parcels.repository import ParcelRepository
from app.features.recipients.repository import RecipientRepository
from app.features.senders.repository import SenderRepository
from app.features.zones.repository import ZoneRepository
from app.seeds.seed import SeedSettings


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    value = os.getenv("TEST_DATABASE_URL")
    if not value:
        pytest.skip("Set TEST_DATABASE_URL to a dedicated PostgreSQL test DB")
    url = make_url(value)
    if url.get_backend_name() != "postgresql" or not (
        url.database and url.database.endswith("_test")
    ):
        pytest.fail("Expected a dedicated PostgreSQL database ending in _test")

    engine = create_engine(url, hide_parameters=True)
    try:
        with engine.connect() as connection:
            database = connection.scalar(select(func.current_database()))
            if database != url.database:
                pytest.fail("Unexpected PostgreSQL database")
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            with Session(
                bind=connection, join_transaction_mode="create_savepoint"
            ) as session:
                yield session
        finally:
            transaction.rollback()


@pytest.fixture
def zone(db: Session) -> Zone:
    return ZoneRepository(db).create(Zone(name="Centre", postal_code="00123"))


@pytest.fixture
def sender(db: Session) -> Sender:
    return SenderRepository(db).create(
        Sender(first_name="Test", last_name="Sender", phone="1", address="A")
    )


@pytest.fixture
def recipient(db: Session) -> Recipient:
    return RecipientRepository(db).create(
        Recipient(first_name="Test", last_name="Client", phone="2", address="B")
    )


@pytest.fixture
def driver(db: Session, zone: Zone) -> Driver:
    return DriverRepository(db).create(
        Driver(
            first_name="Test",
            last_name="Driver",
            phone="3",
            vehicle="Van",
            zone_id=zone.id,
        )
    )


@pytest.fixture
def parcel(db: Session, zone: Zone, sender: Sender, recipient: Recipient) -> Parcel:
    return ParcelRepository(db).create(
        Parcel(
            sender_id=sender.id,
            recipient_id=recipient.id,
            zone_id=zone.id,
            description="Livres",
            weight_kg=Decimal("2.500"),
            destination_city="Safi",
        )
    )


@pytest.fixture(scope="module")
def settings() -> SeedSettings:
    with pytest.MonkeyPatch.context() as env:
        env.setenv("APP_ENV", "test")
        env.setenv("ALLOW_DEMO_SEED", "true")
        for role in Role:
            env.setenv(f"SEED_{role.value.upper()}_PASSWORD", token_hex(16))
        return SeedSettings()
