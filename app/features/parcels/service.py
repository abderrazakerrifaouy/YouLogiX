from typing import Unpack

from app.core.errors import (
    BusinessValidationError,
    ConflictError,
    DriverNotFoundError,
    DriverZoneMismatchError,
    ParcelAlreadyDeliveredError,
    ParcelNotAssignedError,
    ParcelNotDeletableError,
    ParcelNotEditableError,
    ParcelNotFoundError,
    RecipientNotFoundError,
    SenderNotFoundError,
    ZoneNotFoundError,
)
from app.core.logging import get_logger
from app.features.drivers.model import Driver
from app.features.drivers.repository import DriverRepository
from app.features.notifications.model import Notification
from app.features.notifications.repository import NotificationRepository
from app.features.parcels.mapper import to_read
from app.features.parcels.model import Parcel
from app.features.parcels.policy import ParcelStatus, check_transition
from app.features.parcels.repository import ParcelFilters, ParcelPage, ParcelRepository
from app.features.parcels.schema import ParcelCreate, ParcelPatch, ParcelRead
from app.features.recipients.repository import RecipientRepository
from app.features.senders.repository import SenderRepository
from app.features.tracking.mapper import to_tracking
from app.features.tracking.schema import TrackingRead
from app.features.tracking.service import StatusHistoryService
from app.features.zones.repository import ZoneRepository
from app.shared.base_repository import PageOptions
from app.shared.transaction import shared_session, transaction

logger = get_logger(__name__)

STATUS_MESSAGES = {
    ParcelStatus.COLLECTED: "a été collecté",
    ParcelStatus.IN_STOCK: "est en stock",
    ParcelStatus.IN_TRANSIT: "est en transit",
    ParcelStatus.DELIVERED: "a été livré",
}


class ParcelQuery(PageOptions, ParcelFilters, total=False):
    q: str


class ParcelService:
    def __init__(
        self,
        parcels: ParcelRepository,
        senders: SenderRepository,
        recipients: RecipientRepository,
        zones: ZoneRepository,
        drivers: DriverRepository,
        history: StatusHistoryService,
        notifications: NotificationRepository,
    ) -> None:
        self.session = shared_session(
            parcels.session,
            senders.session,
            recipients.session,
            zones.session,
            drivers.session,
            history.session,
            notifications.session,
        )
        self.parcels = parcels
        self.senders = senders
        self.recipients = recipients
        self.zones = zones
        self.drivers = drivers
        self.history = history
        self.notifications = notifications

    def _require(self, parcel_id: int, *, lock: bool = False) -> Parcel:
        lookup = self.parcels.lock_by_id if lock else self.parcels.get_by_id
        parcel = lookup(parcel_id)
        if parcel is None:
            raise ParcelNotFoundError()
        return parcel

    def _lock_driver(self, driver_id: int) -> Driver:
        driver = self.drivers.lock_by_id(driver_id)
        if driver is None:
            raise DriverNotFoundError()
        return driver

    def _check_zone(self, zone_id: int) -> None:
        if not self.zones.exists(zone_id):
            raise ZoneNotFoundError()

    def create(self, data: ParcelCreate) -> ParcelRead:
        """Crée le colis sans affectation et son premier événement."""
        with transaction(self.session):
            if not self.senders.exists(data.sender_id):
                raise SenderNotFoundError()
            if not self.recipients.exists(data.recipient_id):
                raise RecipientNotFoundError()
            self._check_zone(data.zone_id)
            if data.weight_kg <= 0:
                raise BusinessValidationError()

            parcel = self.parcels.create(
                Parcel(**data.model_dump(), status=ParcelStatus.CREATED)
            )
            self.history.add_history(parcel, old_status=None)
            result = to_read(parcel)
        logger.info("Colis créé")
        return result

    def get_by_id(self, parcel_id: int) -> ParcelRead:
        """Retourne un colis non archivé."""
        return to_read(self._require(parcel_id))

    def get_all(self, **options: Unpack[ParcelQuery]) -> list[ParcelRead]:
        """Combine les critères de recherche, le tri et la pagination."""
        return [to_read(row) for row in self.parcels.get_all(**options)]

    def update(self, parcel_id: int, data: ParcelPatch) -> ParcelRead:
        """Corrige les champs autorisés sans modifier statut ni affectation."""
        with transaction(self.session):
            parcel = self._require(parcel_id, lock=True)
            if parcel.status == ParcelStatus.DELIVERED:
                raise ParcelAlreadyDeliveredError()
            if data.zone_id is not None:
                self._check_zone(data.zone_id)
                if parcel.driver_id is not None and data.zone_id != parcel.zone_id:
                    raise DriverZoneMismatchError()
            changes = data.model_dump(exclude_unset=True)
            result = to_read(self.parcels.update(parcel, changes))
        logger.info("Colis modifié")
        return result

    def delete(self, parcel_id: int) -> None:
        """Archive le colis créé sans livreur et conserve son historique."""
        with transaction(self.session):
            parcel = self._require(parcel_id, lock=True)
            if parcel.status != ParcelStatus.CREATED or parcel.driver_id is not None:
                raise ParcelNotDeletableError()
            if self.parcels.archive(parcel_id) is None:
                raise ParcelNotFoundError()
        logger.info("Colis archivé")

    def assign_driver(self, parcel_id: int, driver_id: int | None) -> ParcelRead:
        """Affecte, remplace ou retire un livreur avant la collecte."""
        with transaction(self.session):
            # Toujours verrouiller le livreur avant le colis.
            driver = self._lock_driver(driver_id) if driver_id is not None else None
            parcel = self._require(parcel_id, lock=True)
            if parcel.status == ParcelStatus.DELIVERED:
                raise ParcelAlreadyDeliveredError()
            if driver is not None and driver.zone_id != parcel.zone_id:
                raise DriverZoneMismatchError()
            if parcel.driver_id == driver_id:
                return to_read(parcel)
            if parcel.status != ParcelStatus.CREATED:
                raise ParcelNotEditableError()
            result = to_read(self.parcels.update(parcel, {"driver_id": driver_id}))
        logger.info("Affectation du colis modifiée")
        return result

    def change_status(
        self,
        parcel_id: int,
        status: ParcelStatus | str,
        *,
        driver_id: int | None = None,
    ) -> ParcelRead:
        """Enregistre une seule fois la transition, son journal et sa notification."""
        try:
            target = ParcelStatus(status)
        except ValueError as exc:
            raise BusinessValidationError() from exc

        with transaction(self.session):
            assigned = self._require(parcel_id).driver_id
            if assigned is None:
                raise ParcelNotAssignedError()
            driver = self._lock_driver(assigned)
            parcel = self._require(parcel_id, lock=True)
            # L'affectation a pu changer pendant l'attente des verrous.
            if parcel.driver_id != assigned or (
                driver_id is not None and driver_id != assigned
            ):
                raise ConflictError()
            old = ParcelStatus(parcel.status)
            if old == target:
                return to_read(parcel)
            check_transition(old, target)
            if driver.zone_id != parcel.zone_id:
                raise DriverZoneMismatchError()

            self.parcels.update(parcel, {"status": target})
            event = self.history.add_history(parcel, old_status=old)
            self.notifications.create(
                Notification(
                    history_id=event.id,
                    parcel_id=parcel.id,
                    sender_id=parcel.sender_id,
                    message=f"Le colis {parcel.id} {STATUS_MESSAGES[target]}.",
                )
            )
            result = to_read(parcel)
        logger.info("Statut du colis modifié de %s à %s", old.value, target.value)
        return result

    def get_by_sender(
        self, sender_id: int, **page: Unpack[ParcelPage]
    ) -> list[ParcelRead]:
        """Liste les envois d'un expéditeur."""
        return self.get_all(sender_id=sender_id, **page)

    def get_by_recipient(
        self, recipient_id: int, **page: Unpack[ParcelPage]
    ) -> list[ParcelRead]:
        """Liste les colis adressés au même destinataire."""
        return self.get_all(recipient_id=recipient_id, **page)

    def get_by_driver(
        self, driver_id: int, **page: Unpack[ParcelPage]
    ) -> list[ParcelRead]:
        """Liste les colis affectés au livreur."""
        return self.get_all(driver_id=driver_id, **page)

    def get_by_zone(self, zone_id: int, **page: Unpack[ParcelPage]) -> list[ParcelRead]:
        """Liste les colis de la zone."""
        return self.get_all(zone_id=zone_id, **page)

    def get_by_status(
        self, status: ParcelStatus, **page: Unpack[ParcelPage]
    ) -> list[ParcelRead]:
        """Liste les colis à une étape donnée."""
        return self.get_all(status=status, **page)

    def get_tracking(self, parcel_id: int) -> TrackingRead:
        """Expose les étapes d'un colis visible sans données personnelles."""
        self._require(parcel_id)
        events = self.history.get_by_parcel_id(parcel_id)
        if not events:
            raise ConflictError()
        return to_tracking(parcel_id, events)
