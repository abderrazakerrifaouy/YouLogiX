"""Étapes et priorités définies par les contraintes PostgreSQL."""

from enum import StrEnum

from app.core.errors import InvalidStatusTransitionError


class ParcelStatus(StrEnum):
    CREATED = "created"
    COLLECTED = "collected"
    IN_STOCK = "in_stock"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"


class Priority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


ALLOWED_TRANSITIONS: dict[ParcelStatus, set[ParcelStatus]] = {
    ParcelStatus.CREATED: {ParcelStatus.COLLECTED},
    ParcelStatus.COLLECTED: {ParcelStatus.IN_STOCK},
    ParcelStatus.IN_STOCK: {ParcelStatus.IN_TRANSIT},
    ParcelStatus.IN_TRANSIT: {ParcelStatus.DELIVERED},
    ParcelStatus.DELIVERED: set(),
}


def check_transition(old: ParcelStatus | None, new: ParcelStatus) -> None:
    """N'accepte que la création initiale ou la prochaine étape."""
    allowed = {ParcelStatus.CREATED} if old is None else ALLOWED_TRANSITIONS[old]
    if new not in allowed:
        raise InvalidStatusTransitionError()
