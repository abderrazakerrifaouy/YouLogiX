"""Charge un jeu de démonstration atomique avec python -m app.seeds.seed."""

from decimal import Decimal
from typing import Literal, Self

from pydantic import SecretStr, ValidationError, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import Connection, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.core.dependencies import (
    get_auth_service,
    get_driver_service,
    get_notification_service,
    get_parcel_service,
    get_recipient_service,
    get_sender_service,
    get_zone_service,
)
from app.core.errors import AppError, ConflictError
from app.core.identity import Role
from app.core.models import Parcel, User
from app.features.auth.schema import NewPassword, UserCreate
from app.features.drivers.schema import DriverCreate
from app.features.notifications.schema import NotificationParams
from app.features.parcels.policy import ParcelStatus, Priority
from app.features.parcels.schema import ParcelCreate
from app.features.recipients.schema import RecipientCreate
from app.features.senders.schema import SenderCreate
from app.features.zones.schema import ZoneCreate

ZONES = (
    ("Safi", "46000"),
    ("Casablanca", "20000"),
    ("Rabat", "10000"),
    ("Marrakech", "40000"),
    ("Agadir", "80000"),
    ("Tanger", "90000"),
    ("Fès", "30000"),
    ("Oujda", "60000"),
    ("Meknès", "50000"),
    ("El Jadida", "24000"),
)
FIRST_NAMES = (
    "Salma",
    "Yassine",
    "Imane",
    "Amine",
    "Khadija",
    "Soufiane",
    "Nadia",
    "Hamza",
    "Sara",
    "Mehdi",
    "Hajar",
    "Anas",
    "Zineb",
    "Omar",
    "Malak",
    "Younes",
    "Chaïmae",
    "Ilyas",
    "Asmae",
    "Ayoub",
)
LAST_NAMES = (
    "El Amrani",
    "Bennani",
    "Alaoui",
    "Chraïbi",
    "Tazi",
    "Berrada",
    "El Idrissi",
    "Lamrani",
    "Saïdi",
    "Mansouri",
    "Ouazzani",
    "Benjelloun",
    "Lahlou",
)
VEHICLES = (
    "Renault Kangoo",
    "Scooter 125 cm³",
    "Dacia Dokker",
    "Vélo cargo",
    "Peugeot Partner",
)
GOODS = (
    ("Ordinateur portable", "2.40"),
    ("Smartphone", "0.45"),
    ("Documents", "0.15"),
    ("Vêtements", "1.20"),
    ("Accessoires électroniques", "0.65"),
    ("Livres", "3.10"),
    ("Matériel informatique", "4.80"),
)
ACCOUNTS = {
    f"{role.value}{suffix}@youlogix.test": (role, index)
    for role in Role
    for index, suffix in enumerate(("", "2"))
}


class SeedSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True, frozen=True
    )
    app_env: Literal["development", "test"]
    allow_demo_seed: bool = False
    seed_manager_password: NewPassword
    seed_driver_password: NewPassword
    seed_sender_password: NewPassword
    seed_recipient_password: NewPassword

    @model_validator(mode="after")
    def require_permission(self) -> Self:
        if not self.allow_demo_seed:
            raise ValueError("Le seed de démonstration est désactivé.")
        return self

    def password(self, role: Role) -> SecretStr:
        return {
            Role.MANAGER: self.seed_manager_password,
            Role.DRIVER: self.seed_driver_password,
            Role.SENDER: self.seed_sender_password,
            Role.RECIPIENT: self.seed_recipient_password,
        }[role]


def _already_seeded(db: Session) -> bool:
    users = db.scalars(select(User).where(User.email.in_(ACCOUNTS.keys()))).all()
    marked = db.scalar(
        select(func.count())
        .select_from(Parcel)
        .where(Parcel.description.startswith("[YLX-DEMO-"))
    )
    if not users and not marked:
        return False
    if (
        len(users) == len(ACCOUNTS)
        and marked == 100
        and all(user.role == ACCOUNTS[user.email][0] for user in users)
    ):
        return True
    # Ne jamais rattacher un compte à des données préexistantes en cas de collision.
    raise ConflictError("Jeu de démonstration partiel ou identifiants déjà utilisés.")


def _zones(db: Session) -> list[int]:
    zones = get_zone_service(db)
    ids = []
    for name, code in ZONES:
        existing = zones.get_all(name=name, postal_code=code)
        zone = (
            existing[0]
            if existing
            else zones.create(ZoneCreate(name=name, postal_code=code))
        )
        ids.append(zone.id)
    return ids


def _person(index: int) -> dict[str, str]:
    return {
        "first_name": FIRST_NAMES[index % len(FIRST_NAMES)],
        "last_name": LAST_NAMES[index % len(LAST_NAMES)],
        "phone": f"+21260000{index:04d}",
    }


def _contact(index: int) -> dict[str, str]:
    city = ZONES[index % len(ZONES)][0]
    return {
        **_person(index),
        "address": f"{index + 3} rue des Orangers, {city}",
        "email": f"contact.demo{index}@example.org",
    }


def _parcels(
    db: Session,
    zones: list[int],
    senders: list[int],
    recipients: list[int],
    drivers: list[int],
) -> None:
    parcels = get_parcel_service(db)
    steps = list(ParcelStatus)
    priorities = list(Priority)
    for stage in range(len(steps)):
        for slot, sender_id in enumerate(senders):
            number = stage * len(senders) + slot
            zone = slot % len(zones)
            # Les deux premiers groupes de comptes partagent chacun les cinq étapes.
            group = 0 if slot < 2 else (slot // len(zones) + stage) % 3
            recipient_id = recipients[zone + group * len(zones)]
            goods, weight = GOODS[number % len(GOODS)]
            parcel = parcels.create(
                ParcelCreate(
                    sender_id=sender_id,
                    recipient_id=recipient_id,
                    zone_id=zones[zone],
                    description=f"[YLX-DEMO-{number + 1:03d}] {goods}",
                    destination_city=ZONES[zone][0],
                    weight_kg=Decimal(weight),
                    priority=priorities[number % len(priorities)],
                )
            )
            if stage or slot < len(zones):
                parcels.assign_driver(parcel.id, drivers[zone])
            for status in steps[1 : stage + 1]:
                parcels.change_status(parcel.id, status, driver_id=drivers[zone])

    notifications = get_notification_service(db)
    for sender_id in senders:
        page = notifications.get_all(sender_id, NotificationParams())
        for item in page.items[1::2]:
            notifications.mark_as_read(item.id, sender_id)


def seed(connection: Connection, settings: SeedSettings) -> bool:
    """Les commits des services libèrent uniquement leurs points de sauvegarde."""
    batch = (
        connection.begin_nested() if connection.in_transaction() else connection.begin()
    )
    with (
        batch,
        Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
            expire_on_commit=False,
        ) as db,
    ):
        # Sérialise deux lancements du seed dans la même base jusqu'au commit global.
        connection.execute(
            select(func.pg_advisory_xact_lock(func.hashtext("youlogix.demo")))
        )
        if _already_seeded(db):
            return False

        zones = _zones(db)
        senders = get_sender_service(db)
        recipients = get_recipient_service(db)
        drivers = get_driver_service(db)
        sender_ids = [senders.create(SenderCreate(**_contact(i))).id for i in range(20)]
        recipient_ids = [
            recipients.create(RecipientCreate(**_contact(20 + i))).id for i in range(30)
        ]
        driver_ids = [
            drivers.create(
                DriverCreate(
                    **_person(50 + i),
                    zone_id=zone_id,
                    vehicle=VEHICLES[i % len(VEHICLES)],
                )
            ).id
            for i, zone_id in enumerate(zones)
        ]
        profiles = {
            Role.SENDER: sender_ids,
            Role.RECIPIENT: recipient_ids,
            Role.DRIVER: driver_ids,
        }
        auth = get_auth_service(db)
        for email, (role, index) in ACCOUNTS.items():
            auth.create_user(
                UserCreate(
                    email=email,
                    password=settings.password(role),
                    role=role,
                    profile_id=None if role == Role.MANAGER else profiles[role][index],
                )
            )
        _parcels(db, zones, sender_ids, recipient_ids, driver_ids)
        return True


def main() -> None:
    try:
        settings = SeedSettings()
    except ValidationError:
        raise SystemExit(
            "Seed refusé. APP_ENV doit valoir development ou test, ALLOW_DEMO_SEED=true "
            "et les quatre SEED_*_PASSWORD doivent contenir 12 à 256 caractères."
        ) from None
    try:
        with get_engine().connect() as connection:
            created = seed(connection, settings)
    except ConflictError:
        raise SystemExit("Conflit avec des données existantes. Seed annulé.") from None
    except (SQLAlchemyError, AppError, ValueError):
        raise SystemExit(
            "Seed annulé. Vérifier DATABASE_URL, les migrations et les contraintes."
        ) from None
    print(
        "Jeu de démonstration créé."
        if created
        else "Jeu de démonstration déjà présent."
    )


if __name__ == "__main__":
    main()
