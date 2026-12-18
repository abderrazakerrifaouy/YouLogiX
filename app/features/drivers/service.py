from typing import Unpack

from app.core.errors import (
    DriverNotFoundError,
    ResourceInUseError,
    ZoneNotFoundError,
)
from app.core.logging import get_logger
from app.features.drivers.mapper import to_read
from app.features.drivers.model import Driver
from app.features.drivers.repository import DriverRepository
from app.features.drivers.schema import (
    DriverCreate,
    DriverPage,
    DriverParams,
    DriverPatch,
    DriverRead,
)
from app.features.tracking.repository import StatusHistoryRepository
from app.features.zones.repository import ZoneRepository
from app.shared.base_repository import PageOptions
from app.shared.transaction import shared_session, transaction

logger = get_logger(__name__)


class DriverQuery(PageOptions, total=False):
    q: str
    first_name: str
    last_name: str
    phone: str
    vehicle: str
    zone_id: int


class DriverService:
    def __init__(
        self,
        drivers: DriverRepository,
        zones: ZoneRepository,
        history: StatusHistoryRepository,
    ) -> None:
        self.session = shared_session(drivers.session, zones.session, history.session)
        self.drivers = drivers
        self.zones = zones
        self.history = history

    def _require(self, driver_id: int, *, lock: bool = False) -> Driver:
        lookup = self.drivers.lock_by_id if lock else self.drivers.get_by_id
        driver = lookup(driver_id)
        if driver is None:
            raise DriverNotFoundError()
        return driver

    def _check_zone(self, zone_id: int) -> None:
        if not self.zones.exists(zone_id):
            raise ZoneNotFoundError()

    def create(self, data: DriverCreate) -> DriverRead:
        """Enregistre un livreur dans une zone existante."""
        with transaction(self.session):
            self._check_zone(data.zone_id)
            result = to_read(self.drivers.create(Driver(**data.model_dump())))
        logger.info("Livreur créé et affecté à sa zone")
        return result

    def get_by_id(self, driver_id: int) -> DriverRead:
        """Retourne la fiche du livreur."""
        return to_read(self._require(driver_id))

    def get_all(self, **options: Unpack[DriverQuery]) -> list[DriverRead]:
        """Recherche les livreurs selon les filtres demandés."""
        return [to_read(row) for row in self.drivers.get_all(**options)]

    def get_page(self, params: DriverParams) -> DriverPage:
        """Applique les mêmes filtres aux résultats et au total."""
        filters = params.filters()
        items = self.get_all(**filters, **params.options())
        return DriverPage.build(params, items, lambda: self.drivers.count(**filters))

    def get_by_zone(
        self, zone_id: int, **page: Unpack[PageOptions]
    ) -> list[DriverRead]:
        """Liste les livreurs de la zone."""
        return [to_read(row) for row in self.drivers.get_by_zone_id(zone_id, **page)]

    def update(self, driver_id: int, data: DriverPatch) -> DriverRead:
        """Bloque les changements de zone pendant une livraison active."""
        with transaction(self.session):
            driver = self._require(driver_id, lock=True)
            moved = data.zone_id is not None and driver.zone_id != data.zone_id
            if data.zone_id is not None:
                self._check_zone(data.zone_id)
                if moved and self.drivers.has_active_parcels(driver_id):
                    raise ResourceInUseError()
            result = to_read(
                self.drivers.update(driver, data.model_dump(exclude_unset=True))
            )
        logger.info(
            "Livreur affecté à une nouvelle zone" if moved else "Livreur modifié"
        )
        return result

    def assign_zone(self, driver_id: int, zone_id: int) -> DriverRead:
        """Applique les mêmes contrôles que la modification de fiche."""
        return self.update(driver_id, DriverPatch(zone_id=zone_id))

    def delete(self, driver_id: int) -> None:
        """Conserve le livreur des colis actifs, livrés et des événements passés."""
        with transaction(self.session):
            driver = self._require(driver_id, lock=True)
            if self.drivers.has_assigned_parcels(
                driver_id
            ) or self.history.count_by_driver_id(driver_id):
                raise ResourceInUseError()
            self.drivers.delete(driver)
        logger.info("Livreur supprimé")
