from typing import Unpack

from sqlalchemy import exists, select

from app.core.models import Driver, Parcel
from app.shared.base_repository import BaseRepository, PageOptions


class DriverRepository(BaseRepository[Driver]):
    model = Driver
    sort_fields = ("id", "last_name")
    search_fields = ("first_name", "last_name", "phone", "vehicle")
    filter_fields = (*search_fields, "zone_id")
    writable_fields = frozenset(filter_fields)

    def get_by_phone(
        self, phone: str, **page: Unpack[PageOptions]
    ) -> list[Driver]:
        return self.get_all(phone=phone, **page)

    def get_by_zone_id(
        self, zone_id: int, **page: Unpack[PageOptions]
    ) -> list[Driver]:
        return self.get_all(zone_id=zone_id, **page)

    def search(
        self,
        q: str | None = None,
        *,
        zone_id: int | None = None,
        **page: Unpack[PageOptions],
    ) -> list[Driver]:
        if zone_id is None:
            return self.get_all(q=q, **page)
        return self.get_all(q=q, zone_id=zone_id, **page)

    def has_assigned_parcels(self, driver_id: int) -> bool:
        query = select(exists().where(Parcel.driver_id == driver_id))
        return self.session.execute(query).scalar_one()

    def has_active_parcels(self, driver_id: int) -> bool:
        query = select(
            exists().where(
                Parcel.driver_id == driver_id,
                Parcel.archived_at.is_(None),
                Parcel.status != "delivered",
            )
        )
        return self.session.execute(query).scalar_one()

    def lock_by_id(self, driver_id: int) -> Driver | None:
        return self._lock(select(Driver).where(Driver.id == driver_id))

    def count_by_zone_id(self, zone_id: int) -> int:
        return self.count(zone_id=zone_id)
