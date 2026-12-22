from app.core.errors import (
    InvalidStatusTransitionError,
    ParcelNotAssignedError,
    ParcelNotFoundError,
)
from app.features.parcels.model import Parcel
from app.features.parcels.policy import ParcelStatus, check_transition
from app.features.parcels.repository import ParcelRepository
from app.features.tracking.mapper import to_public_status, to_read
from app.features.tracking.model import StatusHistory
from app.features.tracking.repository import StatusHistoryRepository
from app.features.tracking.schema import HistoryRead, PublicParcelStatus
from app.shared.base_repository import Direction
from app.shared.transaction import shared_session


class StatusHistoryService:
    """Journal en ajout seul. La transaction appartient au service des colis."""

    def __init__(
        self, history: StatusHistoryRepository, parcels: ParcelRepository
    ) -> None:
        self.session = shared_session(history.session, parcels.session)
        self.repository = history
        self.parcels = parcels

    def add_history(
        self, parcel: Parcel, old_status: ParcelStatus | None
    ) -> HistoryRead:
        """Journalise le colis déjà inséré ou verrouillé, sans commit."""
        new_status = ParcelStatus(parcel.status)
        check_transition(old_status, new_status)
        latest = self.repository.get_latest_status(parcel.id)
        if (latest.new_status if latest else None) != old_status:
            raise InvalidStatusTransitionError()
        if old_status is not None and parcel.driver_id is None:
            raise ParcelNotAssignedError()

        # PostgreSQL horodate l'événement et impose un livreur nul à la création.
        event = StatusHistory(
            parcel_id=parcel.id,
            old_status=old_status,
            new_status=new_status,
            driver_id=parcel.driver_id if old_status is not None else None,
        )
        return to_read(self.repository.create(event))

    def _check_parcel(self, parcel_id: int) -> None:
        if not self.parcels.exists(parcel_id, include_archived=True):
            raise ParcelNotFoundError()

    def get_public_status(self, parcel_id: int) -> PublicParcelStatus:
        parcel = self.parcels.get_by_id(parcel_id)
        if parcel is None:
            raise ParcelNotFoundError()
        event = self.repository.get_latest_status(parcel_id)
        if event is None:
            raise ParcelNotFoundError()
        return to_public_status(event, parcel.destination_city)

    def get_by_parcel_id(
        self,
        parcel_id: int,
        *,
        limit: int = 20,
        offset: int = 0,
        direction: Direction = "asc",
    ) -> list[HistoryRead]:
        """Consulte le journal détaillé, même après archivage."""
        rows = self.repository.get_by_parcel_id(
            parcel_id, limit=limit, offset=offset, direction=direction
        )
        if not rows:
            self._check_parcel(parcel_id)
        return [to_read(row) for row in rows]

    def get_last_status(self, parcel_id: int) -> HistoryRead | None:
        """Retourne le dernier événement du colis."""
        self._check_parcel(parcel_id)
        event = self.repository.get_latest_status(parcel_id)
        return to_read(event) if event is not None else None

    def get_all(
        self, *, limit: int = 20, offset: int = 0, direction: Direction = "asc"
    ) -> list[HistoryRead]:
        """Parcourt les événements par horodatage puis identifiant."""
        rows = self.repository.get_all(limit=limit, offset=offset, direction=direction)
        return [to_read(row) for row in rows]
