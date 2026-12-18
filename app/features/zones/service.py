from typing import Unpack

from app.core.errors import AlreadyExistsError, ResourceInUseError, ZoneNotFoundError
from app.core.logging import get_logger
from app.features.zones.mapper import to_read
from app.features.zones.model import Zone
from app.features.zones.repository import ZoneRepository
from app.features.zones.schema import (
    ZoneCreate,
    ZonePage,
    ZoneParams,
    ZonePatch,
    ZoneRead,
)
from app.shared.base_repository import PageOptions
from app.shared.transaction import transaction

logger = get_logger(__name__)


class ZoneQuery(PageOptions, total=False):
    q: str
    name: str
    postal_code: str


class ZoneService:
    def __init__(self, zones: ZoneRepository) -> None:
        self.zones = zones

    def _require(self, zone_id: int, *, lock: bool = False) -> Zone:
        lookup = self.zones.lock_by_id if lock else self.zones.get_by_id
        zone = lookup(zone_id)
        if zone is None:
            raise ZoneNotFoundError()
        return zone

    def _check_unique(
        self, name: str, postal_code: str, current_id: int | None = None
    ) -> None:
        existing = self.zones.get_by_name_and_postal_code(name, postal_code)
        if existing is not None and existing.id != current_id:
            raise AlreadyExistsError()

    def create(self, data: ZoneCreate) -> ZoneRead:
        """Crée une zone dont le couple nom et code postal est libre."""
        with transaction(self.zones.session):
            self._check_unique(data.name, data.postal_code)
            result = to_read(self.zones.create(Zone(**data.model_dump())))
        logger.info("Zone créée")
        return result

    def get_by_id(self, zone_id: int) -> ZoneRead:
        """Retourne la zone demandée."""
        return to_read(self._require(zone_id))

    def get_all(self, **options: Unpack[ZoneQuery]) -> list[ZoneRead]:
        """Recherche les zones par nom, code postal ou texte libre."""
        return [to_read(row) for row in self.zones.get_all(**options)]

    def get_page(self, params: ZoneParams) -> ZonePage:
        """Applique les mêmes filtres aux résultats et au total."""
        filters = params.filters()
        items = self.get_all(**filters, **params.options())
        return ZonePage.build(params, items, lambda: self.zones.count(**filters))

    def get_by_postal_code(
        self, postal_code: str, **page: Unpack[PageOptions]
    ) -> list[ZoneRead]:
        """Liste toutes les zones du code postal."""
        return [
            to_read(row) for row in self.zones.get_by_postal_code(postal_code, **page)
        ]

    def update(self, zone_id: int, data: ZonePatch) -> ZoneRead:
        """Vérifie l'unicité après fusion avec les valeurs conservées."""
        with transaction(self.zones.session):
            zone = self._require(zone_id, lock=True)
            self._check_unique(
                data.name or zone.name, data.postal_code or zone.postal_code, zone.id
            )
            result = to_read(
                self.zones.update(zone, data.model_dump(exclude_unset=True))
            )
        logger.info("Zone modifiée")
        return result

    def delete(self, zone_id: int) -> None:
        """Supprime uniquement les zones sans livreur ni colis."""
        with transaction(self.zones.session):
            zone = self._require(zone_id, lock=True)
            if self.zones.has_assigned_drivers(
                zone_id
            ) or self.zones.has_related_parcels(zone_id):
                raise ResourceInUseError()
            self.zones.delete(zone)
        logger.info("Zone supprimée")
