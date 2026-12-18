from typing import Unpack

from sqlalchemy import exists, select

from app.core.models import Driver, Parcel, Zone
from app.shared.base_repository import BaseRepository, PageOptions


class ZoneRepository(BaseRepository[Zone]):
    model = Zone
    sort_fields = ("id", "name")
    filter_fields = search_fields = ("name", "postal_code")
    writable_fields = frozenset(filter_fields)

    def lock_by_id(self, zone_id: int) -> Zone | None:
        """Relit la zone sous verrou avant une écriture."""
        return self._lock(select(Zone).where(Zone.id == zone_id))

    def get_by_name(
        self, name: str, **page: Unpack[PageOptions]
    ) -> list[Zone]:
        return self.get_all(name=name, **page)

    def get_by_postal_code(
        self, postal_code: str, **page: Unpack[PageOptions]
    ) -> list[Zone]:
        return self.get_all(postal_code=postal_code, **page)

    def get_by_name_and_postal_code(
        self, name: str, postal_code: str
    ) -> Zone | None:
        query = self._query(None, {"name": name, "postal_code": postal_code})
        return self.session.execute(query).scalar_one_or_none()

    def exists_by_name_and_postal_code(
        self, name: str, postal_code: str
    ) -> bool:
        query = self._query(None, {"name": name, "postal_code": postal_code})
        return self._exists(query)

    def has_assigned_drivers(self, zone_id: int) -> bool:
        query = select(exists().where(Driver.zone_id == zone_id))
        return self.session.execute(query).scalar_one()

    def has_related_parcels(self, zone_id: int) -> bool:
        query = select(exists().where(Parcel.zone_id == zone_id))
        return self.session.execute(query).scalar_one()
